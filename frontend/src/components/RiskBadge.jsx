import { RISK_COLORS } from "../constants";

export default function RiskBadge({ band, thinFile }) {
  return (
    <span className="badge-row">
      <span className="badge" style={{ backgroundColor: RISK_COLORS[band] || "#666" }}>
        {band}
      </span>
      {thinFile && <span className="badge badge-muted">Thin File</span>}
    </span>
  );
}
