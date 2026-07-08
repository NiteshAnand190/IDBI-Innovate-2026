import { RISK_BANDS } from "../constants";

export default function Filters({
  search,
  onSearchChange,
  activeBands,
  onToggleBand,
  sector,
  onSectorChange,
  sectors,
  thinFileOnly,
  onThinFileToggle,
  sortBy,
  onSortByChange,
}) {
  return (
    <div className="filters-card">
      <div className="filter-group">
        <label htmlFor="search">Search by business name</label>
        <input
          id="search"
          type="text"
          placeholder="e.g. Shree Traders"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
        />
      </div>

      <div className="filter-group">
        <label>Risk band</label>
        <div className="chip-row">
          {RISK_BANDS.map((band) => (
            <button
              key={band}
              type="button"
              className={`chip ${activeBands.includes(band) ? "chip-active" : ""}`}
              onClick={() => onToggleBand(band)}
            >
              {band}
            </button>
          ))}
        </div>
      </div>

      <div className="filter-group">
        <label htmlFor="sector">Sector</label>
        <select id="sector" value={sector} onChange={(e) => onSectorChange(e.target.value)}>
          <option value="All">All</option>
          {sectors.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      <div className="filter-group filter-checkbox">
        <label>
          <input type="checkbox" checked={thinFileOnly} onChange={(e) => onThinFileToggle(e.target.checked)} />
          Thin-file / low digital footprint only
        </label>
      </div>

      <div className="filter-group">
        <label htmlFor="sort">Sort by</label>
        <select id="sort" value={sortBy} onChange={(e) => onSortByChange(e.target.value)}>
          <option value="score_desc">Overall score (high to low)</option>
          <option value="score_asc">Overall score (low to high)</option>
          <option value="name">Business name</option>
        </select>
      </div>
    </div>
  );
}
