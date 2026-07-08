"""
MSME Financial Health Card - Scoring Engine
=============================================

Transparent, weighted rule-based scorer. No black-box ML classifier - every
number that feeds into the final score is traceable to a raw data field and
a documented formula, so the score can be explained and defended.

-------------------------------------------------------------------------
SUB-SCORES (0-100 each)
-------------------------------------------------------------------------

a) Cash Flow Stability        - from UPI daily inflow/outflow
b) Revenue Consistency        - from GST monthly turnover + filing regularity
c) Formalization/Compliance   - from EPFO employee count + PF consistency
d) Liquidity Behavior         - from overdraft usage + bounced payments
e) Digital Footprint Depth    - how much alternate data exists at all
                                 (this is the "credit visibility" signal
                                 itself, not a creditworthiness judgement)

Each sub-score function also returns a "confidence" (0-1) reflecting how
much underlying data was available. Where confidence is low (e.g. only 3
months of GST filings), the raw computed score is shrunk toward a neutral
midpoint (50) proportionally to (1 - confidence). This stops a business with
2 lucky months of data from scoring as "strong" on noise, and is what lets
a genuinely thin-file (NTC/NTB) applicant surface as "low confidence" rather
than silently defaulting to a misleadingly high or low number.

-------------------------------------------------------------------------
OVERALL HEALTH CARD SCORE - WEIGHTS AND RATIONALE
-------------------------------------------------------------------------

    Cash Flow Stability        25%   <- core repayment-capacity signal
    Revenue Consistency        25%   <- core repayment-capacity signal
    Liquidity Behavior         20%   <- direct stress signal (overdrafts/
                                          bounces predict default risk)
    Formalization/Compliance   15%   <- desirable but many legitimate small
                                          MSMEs are informal; under-weighted
                                          so informality alone doesn't sink
                                          an otherwise healthy business
    Digital Footprint Depth    15%   <- rewards richer, more verifiable data,
                                          but capped low so a thin-file MSME
                                          isn't punished as heavily as one
                                          with genuinely bad behaviour

Cash flow + revenue together carry 50% of the score because they are the
most direct evidence of a business's ability to service debt. Liquidity
behaviour (overdrafts/bounces) is weighted next because it is a leading
indicator of distress. Formalization and digital footprint are included
because they matter to a lender's confidence in the data, but are
deliberately capped so that NTC/NTB businesses with good underlying
behaviour are not automatically scored as high risk just for being
informal or thin-file.

-------------------------------------------------------------------------
RISK BANDS
-------------------------------------------------------------------------
    Strong        : overall >= 70
    Developing    : 45 <= overall < 70
    Fragile       : overall < 45

A separate `thin_file` flag (digital_footprint_depth < 35) is surfaced
alongside the band so the Health Card can distinguish "fragile because the
business is genuinely struggling" from "unscored with confidence because
we barely have any data on them" - the second case is exactly the
NTC/NTB population this project targets, and needs a different lending
conversation than the first.
"""

import json
import os
import numpy as np

INPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "msme_synthetic_data.json")
OUTPUT_JSON_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "msme_scored.json")
OUTPUT_CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "msme_scored_summary.csv")

GST_MONTHS_EXPECTED = 12
UPI_DAYS_EXPECTED = 180

OVERALL_WEIGHTS = {
    "cash_flow_stability": 0.25,
    "revenue_consistency": 0.25,
    "liquidity_behavior": 0.20,
    "formalization_compliance": 0.15,
    "digital_footprint_depth": 0.15,
}

THIN_FILE_THRESHOLD = 35
BAND_STRONG_MIN = 70
BAND_DEVELOPING_MIN = 45


def _clip(x, lo=0, hi=100):
    return float(max(lo, min(hi, x)))


def _shrink_to_neutral(score, confidence, neutral=50):
    """Pull `score` toward `neutral` when confidence (0-1) in the underlying
    data is low. confidence=1 -> score unchanged; confidence=0 -> neutral."""
    return confidence * score + (1 - confidence) * neutral


def _safe_cv(values):
    """Coefficient of variation, guarded against a zero/near-zero mean."""
    values = np.array(values, dtype=float)
    mean = values.mean()
    if abs(mean) < 1e-6:
        return 1.0  # treat as maximally volatile if there's no real average
    return float(values.std() / abs(mean))


def _piecewise_linear(x, breakpoints):
    """Interpolate x -> score across explicit (x_threshold, score) breakpoints,
    sorted by ascending x. Clamped to the first/last score outside the range.

    Used instead of a single-formula curve (e.g. a pure exponential decay) so
    the volatility->score mapping can be tuned to match realistic small-
    business cash-flow/turnover volatility bands, and stated in plain terms
    for a demo: "under 15% volatility is excellent, 15-30% is good, 30-50%
    is weak, above 80% is poor."
    """
    xs = [b[0] for b in breakpoints]
    ys = [b[1] for b in breakpoints]
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            frac = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + frac * (ys[i] - ys[i - 1])
    return ys[-1]


# Volatility (coefficient of variation) -> score breakpoints, shared by cash
# flow stability and revenue consistency. Calibrated against the observed
# CV distribution across archetypes (~0.12 for stable businesses up to
# ~0.5+ for volatile/declining ones) so the bands stay meaningfully apart.
VOLATILITY_SCORE_BREAKPOINTS = [
    (0.00, 100),
    (0.15, 85),
    (0.30, 55),
    (0.50, 30),
    (0.80, 10),
    (1.20, 0),
]


def _linreg_slope_pct(values):
    """Slope of a linear fit over the series, expressed as a fraction of the
    series mean per step (so it's comparable across businesses of any size)."""
    values = np.array(values, dtype=float)
    n = len(values)
    if n < 2:
        return 0.0
    x = np.arange(n)
    slope, _ = np.polyfit(x, values, 1)
    mean = values.mean()
    if abs(mean) < 1e-6:
        return 0.0
    return float(slope / abs(mean))


# ---------------------------------------------------------------------------
# a) Cash Flow Stability
# ---------------------------------------------------------------------------
def score_cash_flow_stability(profile):
    upi = profile["upi_transactions"]
    daily = upi["daily"]
    days_on_record = upi["days_on_record"]

    confidence = min(days_on_record / 90, 1.0)  # 90+ days -> full confidence

    if days_on_record < 5:
        return {"score": 50.0, "confidence": confidence, "details": {"reason": "insufficient_data"}}

    inflows = [d["inflow"] for d in daily]
    outflows = [d["outflow"] for d in daily]
    net = [i - o for i, o in zip(inflows, outflows)]

    inflow_cv = _safe_cv(inflows)
    stability_from_cv = _piecewise_linear(inflow_cv, VOLATILITY_SCORE_BREAKPOINTS)

    positive_days_ratio = sum(1 for n in net if n >= 0) / len(net)

    # trend: compare average inflow in the last third vs first third of the record
    third = max(len(inflows) // 3, 1)
    first_avg = np.mean(inflows[:third])
    last_avg = np.mean(inflows[-third:])
    trend_ratio = last_avg / first_avg if first_avg > 1e-6 else 1.0
    trend_score = _clip(50 + (trend_ratio - 1) * 100, 0, 100)

    raw_score = (
        0.60 * stability_from_cv +
        0.25 * (positive_days_ratio * 100) +
        0.15 * trend_score
    )
    raw_score = _clip(raw_score)
    final_score = _clip(_shrink_to_neutral(raw_score, confidence))

    return {
        "score": round(final_score, 1),
        "confidence": round(confidence, 2),
        "details": {
            "days_on_record": days_on_record,
            "inflow_coefficient_of_variation": round(inflow_cv, 3),
            "positive_net_cash_flow_days_ratio": round(positive_days_ratio, 3),
            "inflow_trend_ratio_last_vs_first_third": round(trend_ratio, 3),
        },
    }


# ---------------------------------------------------------------------------
# b) Revenue Consistency
# ---------------------------------------------------------------------------
def score_revenue_consistency(profile):
    gst = profile["gst"]
    turnover = [t for t in gst["monthly_turnover"] if t is not None]
    delays = [d for d in gst["filing_delays_days"] if d is not None]
    months_present = gst["months_on_record"]

    confidence = min(months_present / 6, 1.0)  # 6+ months -> full confidence

    if months_present < 2:
        return {"score": 50.0, "confidence": confidence, "details": {"reason": "insufficient_data"}}

    turnover_cv = _safe_cv(turnover)
    consistency_from_cv = _piecewise_linear(turnover_cv, VOLATILITY_SCORE_BREAKPOINTS)

    trend_pct = _linreg_slope_pct(turnover)
    trend_score = _clip(50 + trend_pct * 800, 0, 100)  # scale small monthly % growth into 0-100

    on_time_ratio = sum(1 for d in delays if d == 0) / len(delays)
    avg_delay = np.mean(delays) if delays else 0
    filing_score = _clip(on_time_ratio * 100 - avg_delay * 1.5)

    raw_score = (
        0.50 * consistency_from_cv +
        0.25 * trend_score +
        0.25 * filing_score
    )
    raw_score = _clip(raw_score)
    final_score = _clip(_shrink_to_neutral(raw_score, confidence))

    return {
        "score": round(final_score, 1),
        "confidence": round(confidence, 2),
        "details": {
            "months_on_record": months_present,
            "turnover_coefficient_of_variation": round(turnover_cv, 3),
            "monthly_trend_pct": round(trend_pct * 100, 2),
            "on_time_filing_ratio": round(on_time_ratio, 3),
            "avg_filing_delay_days": round(float(avg_delay), 1),
        },
    }


# ---------------------------------------------------------------------------
# c) Formalization / Compliance
# ---------------------------------------------------------------------------
def score_formalization_compliance(profile):
    epfo = profile["epfo"]
    registered = epfo["registered"]
    employees = epfo["employee_count"]
    compliant_months = epfo["pf_compliant_months"]
    total_months = epfo["total_months_tracked"]

    confidence = 1.0 if registered else 0.5  # unregistered is itself informative, not "missing"

    if not registered:
        # Being unregistered is common for very small/young MSMEs and is not
        # itself a red flag - but it caps the achievable score since there is
        # no compliance trail to verify.
        return {
            "score": 20.0,
            "confidence": confidence,
            "details": {"registered": False, "reason": "no_epfo_registration"},
        }

    # log-scaled headcount credit: rewards having any formal employees, with
    # diminishing returns so a 200-employee firm doesn't dwarf a 20-employee one
    employee_score = _clip(100 * np.log1p(employees) / np.log1p(30))
    compliance_ratio = compliant_months / total_months if total_months else 0.0
    compliance_score = compliance_ratio * 100

    raw_score = (
        0.20 * 100 +            # registration baseline credit
        0.30 * employee_score +
        0.50 * compliance_score
    )
    final_score = _clip(raw_score)

    return {
        "score": round(final_score, 1),
        "confidence": round(confidence, 2),
        "details": {
            "registered": True,
            "employee_count": employees,
            "pf_compliance_ratio": round(compliance_ratio, 3),
        },
    }


# ---------------------------------------------------------------------------
# d) Liquidity Behavior
# ---------------------------------------------------------------------------
def score_liquidity_behavior(profile):
    aa = profile["aa_signals"]
    gst = profile["gst"]
    upi = profile["upi_transactions"]

    days_on_record = upi["days_on_record"]
    confidence = min(days_on_record / 90, 1.0)

    overdraft_ratio = aa["overdraft_days_used"] / max(days_on_record, 1)
    overdraft_score = _clip(100 * np.exp(-6.0 * overdraft_ratio))

    # bounces are a strong negative signal - penalize steeply, ~2 bounces halves the score
    bounce_score = _clip(100 * np.exp(-0.35 * aa["bounced_payments_count"]))

    turnover = [t for t in gst["monthly_turnover"] if t is not None]
    avg_monthly_turnover = np.mean(turnover) if turnover else None
    if avg_monthly_turnover and avg_monthly_turnover > 1e-6:
        # balance-to-turnover coverage ratio: how many months of turnover the
        # average balance could cushion - a simple liquidity-buffer proxy
        coverage_ratio = aa["avg_monthly_balance"] / avg_monthly_turnover
        balance_score = _clip(100 * min(coverage_ratio / 0.5, 1.0))  # 0.5x monthly turnover as buffer -> full score
    else:
        balance_score = 50.0  # no revenue reference available, stay neutral

    raw_score = (
        0.40 * overdraft_score +
        0.35 * bounce_score +
        0.25 * balance_score
    )
    raw_score = _clip(raw_score)
    final_score = _clip(_shrink_to_neutral(raw_score, confidence))

    return {
        "score": round(final_score, 1),
        "confidence": round(confidence, 2),
        "details": {
            "overdraft_days_used": aa["overdraft_days_used"],
            "overdraft_ratio": round(overdraft_ratio, 3),
            "bounced_payments_count": aa["bounced_payments_count"],
            "avg_monthly_balance": aa["avg_monthly_balance"],
            "balance_to_turnover_coverage_ratio": (
                round(aa["avg_monthly_balance"] / avg_monthly_turnover, 3) if avg_monthly_turnover else None
            ),
        },
    }


# ---------------------------------------------------------------------------
# e) Digital Footprint Depth ("credit visibility")
# ---------------------------------------------------------------------------
def score_digital_footprint_depth(profile):
    gst_completeness = profile["gst"]["months_on_record"] / GST_MONTHS_EXPECTED
    upi_completeness = profile["upi_transactions"]["days_on_record"] / UPI_DAYS_EXPECTED
    epfo_completeness = 1.0 if profile["epfo"]["registered"] else 0.0

    raw_score = (
        0.40 * (gst_completeness * 100) +
        0.40 * (upi_completeness * 100) +
        0.20 * (epfo_completeness * 100)
    )
    final_score = _clip(raw_score)

    return {
        "score": round(final_score, 1),
        "confidence": 1.0,  # this sub-score IS the confidence signal for the others
        "details": {
            "gst_completeness": round(gst_completeness, 2),
            "upi_completeness": round(upi_completeness, 2),
            "epfo_registered": profile["epfo"]["registered"],
        },
    }


# ---------------------------------------------------------------------------
# Combine into overall Health Card score
# ---------------------------------------------------------------------------
def compute_health_card(profile):
    sub_scores = {
        "cash_flow_stability": score_cash_flow_stability(profile),
        "revenue_consistency": score_revenue_consistency(profile),
        "formalization_compliance": score_formalization_compliance(profile),
        "liquidity_behavior": score_liquidity_behavior(profile),
        "digital_footprint_depth": score_digital_footprint_depth(profile),
    }

    overall = sum(
        sub_scores[key]["score"] * weight
        for key, weight in OVERALL_WEIGHTS.items()
    )
    overall = round(_clip(overall), 1)

    if overall >= BAND_STRONG_MIN:
        risk_band = "Strong"
    elif overall >= BAND_DEVELOPING_MIN:
        risk_band = "Developing"
    else:
        risk_band = "Fragile"

    thin_file = sub_scores["digital_footprint_depth"]["score"] < THIN_FILE_THRESHOLD

    return {
        "msme_id": profile["msme_id"],
        "business_name": profile["business_name"],
        "sector": profile["sector"],
        "state": profile["state"],
        "city": profile["city"],
        "years_in_operation": profile["years_in_operation"],
        "overall_score": overall,
        "risk_band": risk_band,
        "thin_file": thin_file,
        "sub_scores": sub_scores,
        "weights_used": OVERALL_WEIGHTS,
    }


def main():
    with open(INPUT_PATH) as f:
        profiles = json.load(f)

    results = [compute_health_card(p) for p in profiles]

    os.makedirs(os.path.dirname(OUTPUT_JSON_PATH), exist_ok=True)
    with open(OUTPUT_JSON_PATH, "w") as f:
        json.dump(results, f, indent=2)

    import csv
    with open(OUTPUT_CSV_PATH, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "msme_id", "business_name", "sector", "state", "city",
            "years_in_operation", "overall_score", "risk_band", "thin_file",
            "cash_flow_stability", "revenue_consistency",
            "formalization_compliance", "liquidity_behavior",
            "digital_footprint_depth",
        ])
        for r in results:
            ss = r["sub_scores"]
            writer.writerow([
                r["msme_id"], r["business_name"], r["sector"], r["state"], r["city"],
                r["years_in_operation"], r["overall_score"], r["risk_band"], r["thin_file"],
                ss["cash_flow_stability"]["score"],
                ss["revenue_consistency"]["score"],
                ss["formalization_compliance"]["score"],
                ss["liquidity_behavior"]["score"],
                ss["digital_footprint_depth"]["score"],
            ])

    band_counts = {}
    for r in results:
        band_counts[r["risk_band"]] = band_counts.get(r["risk_band"], 0) + 1
    thin_file_count = sum(1 for r in results if r["thin_file"])

    print(f"Scored {len(results)} MSMEs -> {os.path.abspath(OUTPUT_JSON_PATH)}")
    print(f"Summary CSV -> {os.path.abspath(OUTPUT_CSV_PATH)}")
    print("Risk band distribution:", band_counts)
    print("Thin-file (low digital footprint) count:", thin_file_count)


if __name__ == "__main__":
    main()
