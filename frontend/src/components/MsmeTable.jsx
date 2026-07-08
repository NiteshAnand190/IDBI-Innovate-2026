import RiskBadge from "./RiskBadge";

export default function MsmeTable({ msmes, selectedId, onSelect }) {
  if (msmes.length === 0) {
    return <p className="empty-state">No MSMEs match the current filters.</p>;
  }

  return (
    <div className="table-wrapper">
      <table className="msme-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Business Name</th>
            <th>Sector</th>
            <th>Location</th>
            <th>Score</th>
            <th>Risk Band</th>
          </tr>
        </thead>
        <tbody>
          {msmes.map((m) => (
            <tr
              key={m.msme_id}
              className={m.msme_id === selectedId ? "row-selected" : ""}
              onClick={() => onSelect(m.msme_id)}
            >
              <td>{m.msme_id}</td>
              <td>{m.business_name}</td>
              <td>{m.sector}</td>
              <td>
                {m.city}, {m.state}
              </td>
              <td className="score-cell">{m.overall_score}</td>
              <td>
                <RiskBadge band={m.risk_band} thinFile={m.thin_file} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
