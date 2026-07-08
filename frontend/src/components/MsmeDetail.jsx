import { useEffect, useState } from "react";
import RiskBadge from "./RiskBadge";
import SubscoreRadar from "./SubscoreRadar";
import { fetchExplanation } from "../api";
import { SUBSCORE_LABELS } from "../constants";

function formatPercent(fraction) {
  if (fraction === null || fraction === undefined) return "—";
  return `${Math.round(fraction * 100)}%`;
}

function formatCurrency(amount) {
  if (amount === null || amount === undefined) return "—";
  return `₹${Number(amount).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

function DataPoint({ label, value }) {
  return (
    <div className="data-point">
      <span className="data-point-label">{label}</span>
      <span className="data-point-value">{value}</span>
    </div>
  );
}

export default function MsmeDetail({ detail }) {
  const [explanation, setExplanation] = useState(null);
  const [explanationError, setExplanationError] = useState(null);
  const [loadingExplanation, setLoadingExplanation] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setExplanation(null);
    setExplanationError(null);
    setLoadingExplanation(true);

    fetchExplanation(detail.msme_id)
      .then((data) => {
        if (!cancelled) setExplanation(data.explanation);
      })
      .catch((err) => {
        if (!cancelled) setExplanationError(err);
      })
      .finally(() => {
        if (!cancelled) setLoadingExplanation(false);
      });

    return () => {
      cancelled = true;
    };
  }, [detail.msme_id]);

  const ss = detail.sub_scores;
  const gst = ss.revenue_consistency.details;
  const upi = ss.cash_flow_stability.details;
  const epfo = ss.formalization_compliance.details;
  const aa = ss.liquidity_behavior.details;

  return (
    <div className="detail-card">
      <div className="detail-header">
        <div>
          <h2>{detail.business_name}</h2>
          <p className="detail-subtitle">
            {detail.sector} · {detail.city}, {detail.state} · {detail.years_in_operation} years in operation
          </p>
          <RiskBadge band={detail.risk_band} thinFile={detail.thin_file} />
        </div>
        <div className="score-hero">
          <span className="score-hero-label">Overall Health Card Score</span>
          <span className="score-hero-value">{detail.overall_score} / 100</span>
        </div>
      </div>

      <div className="detail-grid">
        <div className="panel">
          <h3>Sub-score breakdown</h3>
          <SubscoreRadar subScores={ss} />
          <table className="subscore-table">
            <tbody>
              {Object.entries(ss).map(([key, value]) => (
                <tr key={key}>
                  <td>{SUBSCORE_LABELS[key]}</td>
                  <td className="score-cell">{value.score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="panel">
          <h3>Plain-language explanation</h3>
          {loadingExplanation && <p className="muted">Generating explanation…</p>}
          {explanationError && (
            <p className="warning-box">
              {explanationError.status === 500
                ? "LLM explanation unavailable: the backend has no ANTHROPIC_API_KEY configured."
                : `Could not generate explanation: ${explanationError.message}`}
            </p>
          )}
          {explanation && <p className="explanation-box">{explanation}</p>}
        </div>
      </div>

      <h3>Key raw data points</h3>
      <div className="raw-data-grid">
        <div className="panel">
          <h4>GST Filings</h4>
          <DataPoint label="Months on record" value={`${gst.months_on_record} / 12`} />
          <DataPoint label="Turnover volatility (CV)" value={gst.turnover_coefficient_of_variation} />
          <DataPoint label="Monthly trend" value={`${gst.monthly_trend_pct}%`} />
          <DataPoint label="On-time filing ratio" value={formatPercent(gst.on_time_filing_ratio)} />
          <DataPoint label="Avg filing delay" value={`${gst.avg_filing_delay_days} days`} />
        </div>

        <div className="panel">
          <h4>UPI / Bank Transactions</h4>
          <DataPoint label="Days on record" value={`${upi.days_on_record} / 180`} />
          <DataPoint label="Inflow volatility (CV)" value={upi.inflow_coefficient_of_variation} />
          <DataPoint
            label="Positive cash-flow days"
            value={formatPercent(upi.positive_net_cash_flow_days_ratio)}
          />
          <DataPoint
            label="Inflow trend (last vs first third)"
            value={upi.inflow_trend_ratio_last_vs_first_third}
          />
        </div>

        <div className="panel">
          <h4>EPFO / Formalization</h4>
          <DataPoint label="Registered" value={epfo.registered ? "Yes" : "No"} />
          {epfo.registered && (
            <>
              <DataPoint label="Employee count" value={epfo.employee_count} />
              <DataPoint label="PF compliance ratio" value={formatPercent(epfo.pf_compliance_ratio)} />
            </>
          )}
        </div>

        <div className="panel">
          <h4>Account Aggregator Signals</h4>
          <DataPoint label="Overdraft days used" value={aa.overdraft_days_used} />
          <DataPoint label="Bounced payments" value={aa.bounced_payments_count} />
          <DataPoint label="Avg monthly balance" value={formatCurrency(aa.avg_monthly_balance)} />
          <DataPoint
            label="Balance-to-turnover coverage"
            value={aa.balance_to_turnover_coverage_ratio ?? "—"}
          />
        </div>
      </div>
    </div>
  );
}
