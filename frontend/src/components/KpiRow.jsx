import { RISK_COLORS } from "../constants";

export default function KpiRow({ total, counts }) {
  return (
    <div className="kpi-row">
      <div className="kpi-card">
        <span className="kpi-label">Total MSMEs</span>
        <span className="kpi-value">{total}</span>
      </div>
      {Object.entries(counts).map(([band, count]) => (
        <div className="kpi-card" key={band}>
          <span className="kpi-label" style={{ color: RISK_COLORS[band] }}>
            {band}
          </span>
          <span className="kpi-value">{count}</span>
        </div>
      ))}
    </div>
  );
}
