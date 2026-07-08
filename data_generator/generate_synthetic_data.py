"""
Synthetic MSME data generator for the Financial Health Card prototype.

Generates ~200 synthetic MSME profiles spanning four archetypes:
  - strong            : stable revenue, compliant, low-risk liquidity behaviour
  - developing        : mixed signals, moderate volatility
  - fragile           : declining/volatile revenue, poor compliance, liquidity stress
  - credit_invisible  : very sparse data across all sources (short history,
                         missing EPFO/GST registration) - the "NTC/NTB" case

The archetype is stored on each record for narrative/demo purposes only.
The scoring engine (scoring_engine/) never reads `archetype` - it derives
every sub-score purely from the raw data fields, the same way it would for
a real MSME whose true risk category is unknown.

Output: data/msme_synthetic_data.json
"""

import json
import os
import numpy as np

SEED = 42
N_PROFILES = 200
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "msme_synthetic_data.json")

GST_MONTHS = 12          # months of GST turnover history
UPI_DAYS_FULL = 180      # days of UPI history for a "full data" profile

SECTORS = [
    "Textiles & Garments", "Food Processing", "Electronics Retail",
    "Auto Components", "Construction Materials", "IT Services",
    "Handicrafts & Handloom", "Pharma Distribution", "Agro Trading",
    "Printing & Packaging",
]

STATE_CITY = [
    ("Maharashtra", "Pune"), ("Maharashtra", "Nashik"),
    ("Gujarat", "Surat"), ("Gujarat", "Rajkot"),
    ("Tamil Nadu", "Coimbatore"), ("Tamil Nadu", "Tiruppur"),
    ("Karnataka", "Bengaluru"), ("Karnataka", "Hubballi"),
    ("Uttar Pradesh", "Kanpur"), ("Uttar Pradesh", "Noida"),
    ("Delhi", "New Delhi"), ("Rajasthan", "Jaipur"),
    ("West Bengal", "Kolkata"), ("Punjab", "Ludhiana"),
]

NAME_PREFIXES = ["Shree", "Bharat", "Sai", "Om", "Krishna", "National", "New India",
                  "Laxmi", "Ganesh", "Sunrise", "Royal", "Deccan", "Vishwa", "Prime"]
NAME_SUFFIXES = ["Traders", "Industries", "Enterprises", "Textiles", "Exports",
                  "Agro", "Electronics", "Solutions", "Fabricators", "Distributors"]

ARCHETYPES = ["strong", "developing", "fragile", "credit_invisible"]
ARCHETYPE_WEIGHTS = [0.28, 0.34, 0.26, 0.12]


def make_business_name(rng, sector):
    prefix = rng.choice(NAME_PREFIXES)
    suffix = rng.choice(NAME_SUFFIXES)
    return f"{prefix} {suffix}"


def generate_gst(rng, archetype):
    """12-month GST turnover history + filing delay record."""
    if archetype == "strong":
        base = rng.uniform(400_000, 1_200_000)
        trend = rng.uniform(0.005, 0.02)      # slight monthly growth
        noise_sd = 0.05
        delay_prob, delay_range = 0.05, (1, 5)
        months_present = GST_MONTHS
    elif archetype == "developing":
        base = rng.uniform(150_000, 500_000)
        trend = rng.uniform(-0.01, 0.015)
        noise_sd = 0.12
        delay_prob, delay_range = 0.25, (1, 15)
        months_present = GST_MONTHS
    elif archetype == "fragile":
        base = rng.uniform(80_000, 350_000)
        trend = rng.uniform(-0.04, -0.005)    # declining
        noise_sd = 0.25
        delay_prob, delay_range = 0.55, (5, 30)
        months_present = GST_MONTHS
    else:  # credit_invisible
        base = rng.uniform(50_000, 200_000)
        trend = rng.uniform(-0.02, 0.02)
        noise_sd = 0.3
        delay_prob, delay_range = 0.4, (5, 25)
        months_present = int(rng.integers(2, 5))  # only 2-4 months of filings exist

    seasonal = 1 + 0.15 * np.sin(np.linspace(0, 2 * np.pi, GST_MONTHS) + rng.uniform(0, np.pi))

    turnover = []
    filing_delays = []
    for m in range(GST_MONTHS):
        if m < months_present:
            val = base * (1 + trend) ** m * seasonal[m] * (1 + rng.normal(0, noise_sd))
            turnover.append(round(max(val, 0), 2))
            delay = int(rng.integers(*delay_range)) if rng.random() < delay_prob else 0
            filing_delays.append(delay)
        else:
            turnover.append(None)          # not filed / no record
            filing_delays.append(None)

    return {
        "gstin_registered": archetype != "credit_invisible" or rng.random() < 0.3,
        "months_on_record": months_present,
        "monthly_turnover": turnover,
        "filing_delays_days": filing_delays,
    }


def generate_upi(rng, archetype):
    """Daily inflow/outflow for up to 180 days."""
    if archetype == "strong":
        avg_inflow = rng.uniform(15_000, 45_000)
        vol = 0.12
        days_present = UPI_DAYS_FULL
    elif archetype == "developing":
        avg_inflow = rng.uniform(6_000, 20_000)
        vol = 0.28
        days_present = UPI_DAYS_FULL
    elif archetype == "fragile":
        avg_inflow = rng.uniform(3_000, 12_000)
        vol = 0.5
        days_present = UPI_DAYS_FULL
    else:  # credit_invisible
        avg_inflow = rng.uniform(2_000, 8_000)
        vol = 0.45
        days_present = int(rng.integers(20, 60))  # thin transaction history

    seasonal = 1 + 0.2 * np.sin(np.linspace(0, 4 * np.pi, days_present) + rng.uniform(0, np.pi))
    daily = []
    for d in range(days_present):
        inflow = max(avg_inflow * seasonal[d] * (1 + rng.normal(0, vol)), 0)
        outflow_ratio = rng.uniform(0.75, 1.05) if archetype in ("strong", "developing") else rng.uniform(0.85, 1.25)
        outflow = max(inflow * outflow_ratio * (1 + rng.normal(0, vol * 0.5)), 0)
        daily.append({"day_index": d, "inflow": round(inflow, 2), "outflow": round(outflow, 2)})

    return {"days_on_record": days_present, "daily": daily}


def generate_epfo(rng, archetype):
    if archetype == "strong":
        registered = True
        employees = int(rng.integers(15, 120))
        compliant_months = int(rng.integers(11, 13))
    elif archetype == "developing":
        registered = rng.random() < 0.75
        employees = int(rng.integers(5, 40)) if registered else 0
        compliant_months = int(rng.integers(6, 11)) if registered else 0
    elif archetype == "fragile":
        registered = rng.random() < 0.5
        employees = int(rng.integers(2, 20)) if registered else 0
        compliant_months = int(rng.integers(1, 7)) if registered else 0
    else:  # credit_invisible
        registered = rng.random() < 0.15
        employees = int(rng.integers(1, 6)) if registered else 0
        compliant_months = int(rng.integers(0, 4)) if registered else 0

    return {
        "registered": registered,
        "employee_count": employees,
        "pf_compliant_months": compliant_months,
        "total_months_tracked": 12 if registered else 0,
    }


def generate_aa_signals(rng, archetype):
    if archetype == "strong":
        overdraft_days = int(rng.integers(0, 5))
        bounces = int(rng.integers(0, 1))
        avg_balance = rng.uniform(60_000, 300_000)
    elif archetype == "developing":
        overdraft_days = int(rng.integers(3, 20))
        bounces = int(rng.integers(0, 3))
        avg_balance = rng.uniform(20_000, 80_000)
    elif archetype == "fragile":
        overdraft_days = int(rng.integers(20, 90))
        bounces = int(rng.integers(2, 10))
        avg_balance = rng.uniform(2_000, 25_000)
    else:  # credit_invisible
        overdraft_days = int(rng.integers(0, 15))
        bounces = int(rng.integers(0, 4))
        avg_balance = rng.uniform(1_000, 15_000)

    return {
        "overdraft_days_used": overdraft_days,
        "bounced_payments_count": bounces,
        "avg_monthly_balance": round(avg_balance, 2),
    }


def generate_profile(idx, rng):
    archetype = rng.choice(ARCHETYPES, p=ARCHETYPE_WEIGHTS)
    sector = rng.choice(SECTORS)
    state, city = STATE_CITY[rng.integers(0, len(STATE_CITY))]
    years_in_operation = round(float(rng.uniform(0.5, 15)), 1)

    return {
        "msme_id": f"MSME{idx:04d}",
        "business_name": make_business_name(rng, sector),
        "sector": sector,
        "state": state,
        "city": city,
        "years_in_operation": years_in_operation,
        "archetype": archetype,  # ground truth label, NOT used by the scorer
        "gst": generate_gst(rng, archetype),
        "upi_transactions": generate_upi(rng, archetype),
        "epfo": generate_epfo(rng, archetype),
        "aa_signals": generate_aa_signals(rng, archetype),
    }


def main():
    master_rng = np.random.default_rng(SEED)
    profiles = []
    for i in range(1, N_PROFILES + 1):
        # derive a per-profile rng so profiles are independent but reproducible
        profile_rng = np.random.default_rng(master_rng.integers(0, 2**32 - 1))
        profiles.append(generate_profile(i, profile_rng))

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w") as f:
        json.dump(profiles, f, indent=2)

    counts = {a: sum(1 for p in profiles if p["archetype"] == a) for a in ARCHETYPES}
    print(f"Generated {len(profiles)} MSME profiles -> {os.path.abspath(OUTPUT_PATH)}")
    print("Archetype distribution:", counts)


if __name__ == "__main__":
    main()
