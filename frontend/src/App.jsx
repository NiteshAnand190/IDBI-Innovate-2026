import { useEffect, useMemo, useState } from "react";
import Filters from "./components/Filters";
import KpiRow from "./components/KpiRow";
import MsmeTable from "./components/MsmeTable";
import MsmeDetail from "./components/MsmeDetail";
import { fetchMsmeDetail, fetchMsmeList } from "./api";
import { RISK_BANDS } from "./constants";
import "./App.css";

export default function App() {
  const [msmes, setMsmes] = useState([]);
  const [listError, setListError] = useState(null);
  const [loadingList, setLoadingList] = useState(true);

  const [search, setSearch] = useState("");
  const [activeBands, setActiveBands] = useState([...RISK_BANDS]);
  const [sector, setSector] = useState("All");
  const [thinFileOnly, setThinFileOnly] = useState(false);
  const [sortBy, setSortBy] = useState("score_desc");

  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailError, setDetailError] = useState(null);

  useEffect(() => {
    fetchMsmeList()
      .then((data) => {
        setMsmes(data);
        if (data.length > 0) setSelectedId(data[0].msme_id);
      })
      .catch((err) => setListError(err))
      .finally(() => setLoadingList(false));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    setDetail(null);
    setDetailError(null);
    fetchMsmeDetail(selectedId)
      .then(setDetail)
      .catch((err) => setDetailError(err));
  }, [selectedId]);

  const sectors = useMemo(
    () => [...new Set(msmes.map((m) => m.sector))].sort(),
    [msmes]
  );

  const filtered = useMemo(() => {
    let rows = msmes.filter((m) => activeBands.includes(m.risk_band));
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      rows = rows.filter((m) => m.business_name.toLowerCase().includes(q));
    }
    if (sector !== "All") {
      rows = rows.filter((m) => m.sector === sector);
    }
    if (thinFileOnly) {
      rows = rows.filter((m) => m.thin_file);
    }
    const sorted = [...rows];
    if (sortBy === "score_desc") sorted.sort((a, b) => b.overall_score - a.overall_score);
    else if (sortBy === "score_asc") sorted.sort((a, b) => a.overall_score - b.overall_score);
    else sorted.sort((a, b) => a.business_name.localeCompare(b.business_name));
    return sorted;
  }, [msmes, search, activeBands, sector, thinFileOnly, sortBy]);

  const counts = useMemo(() => {
    const c = { Strong: 0, Developing: 0, Fragile: 0 };
    msmes.forEach((m) => {
      if (c[m.risk_band] !== undefined) c[m.risk_band] += 1;
    });
    return c;
  }, [msmes]);

  function toggleBand(band) {
    setActiveBands((prev) =>
      prev.includes(band) ? prev.filter((b) => b !== band) : [...prev, band]
    );
  }

  if (loadingList) {
    return (
      <div className="app-shell">
        <p className="muted">Loading MSME portfolio…</p>
      </div>
    );
  }

  if (listError) {
    return (
      <div className="app-shell">
        <p className="warning-box">
          Could not reach the API. Make sure the backend is running and
          VITE_API_BASE_URL points to it. ({listError.message})
        </p>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <h1>MSME Financial Health Card</h1>
        <p className="app-subtitle">
          AI-driven credit visibility for New-to-Credit / New-to-Bank MSMEs —
          aggregating GST, UPI, EPFO, and Account Aggregator signals into an
          explainable score.
        </p>
      </header>

      <KpiRow total={msmes.length} counts={counts} />

      <Filters
        search={search}
        onSearchChange={setSearch}
        activeBands={activeBands}
        onToggleBand={toggleBand}
        sector={sector}
        onSectorChange={setSector}
        sectors={sectors}
        thinFileOnly={thinFileOnly}
        onThinFileToggle={setThinFileOnly}
        sortBy={sortBy}
        onSortByChange={setSortBy}
      />

      <h2 className="section-title">
        MSME Portfolio ({filtered.length} of {msmes.length})
      </h2>
      <MsmeTable msmes={filtered} selectedId={selectedId} onSelect={setSelectedId} />

      <h2 className="section-title">MSME Detail</h2>
      {detailError && (
        <p className="warning-box">Could not load detail: {detailError.message}</p>
      )}
      {detail && <MsmeDetail detail={detail} />}
    </div>
  );
}
