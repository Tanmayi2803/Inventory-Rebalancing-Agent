import { useEffect, useMemo, useState } from "react";
import { getAnalysis, getHealth, getMetadata, getSummary, getTransfers } from "./api.js";
import { summaryErrorText } from "./format.js";
import {
  DEFAULT_FILTERS,
  DEFAULT_SORT,
  HEALTHY,
  STATUS_FLAGGED,
  filterRows,
  sortRows,
} from "./tableLogic.js";
import AiSummary from "./components/AiSummary.jsx";
import CapacityContext from "./components/CapacityContext.jsx";
import DateControl from "./components/DateControl.jsx";
import Filters from "./components/Filters.jsx";
import InventoryTable from "./components/InventoryTable.jsx";
import StatusCards from "./components/StatusCards.jsx";
import TransferSuggestions from "./components/TransferSuggestions.jsx";

// One screen. React only displays what the backend returns: every number,
// status and severity comes from Python.
export default function App() {
  const [startup, setStartup] = useState({ state: "loading" });
  const [date, setDate] = useState("");
  const [analysis, setAnalysis] = useState({ state: "idle" });
  const [summary, setSummary] = useState({ state: "idle" });
  const [transfers, setTransfers] = useState({ state: "idle" });
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [sort, setSort] = useState(DEFAULT_SORT);
  const [openKey, setOpenKey] = useState(null);

  // On load: health and metadata. If either fails, no table is shown.
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getHealth(controller.signal), getMetadata(controller.signal)])
      .then(([health, metadata]) => {
        if (controller.signal.aborted) return;
        setStartup({ state: "ok", health, metadata });
        setDate(metadata.analysis_end); // 2026-11-30, the required example
      })
      .catch((error) => {
        if (!controller.signal.aborted) setStartup({ state: "error", error: error.message });
      });
    return () => controller.abort();
  }, []);

  // For each date: analysis and summary are loaded separately, so a failed
  // summary never hides the table. A new date first clears the old result, and
  // answers for an older date are ignored, so a previous date's rows never show.
  useEffect(() => {
    setOpenKey(null);
    if (!date) {
      setAnalysis({ state: "idle" });
      setSummary({ state: "idle" });
      setTransfers({ state: "idle" });
      return undefined;
    }
    const controller = new AbortController();
    setAnalysis({ state: "loading" });
    setSummary({ state: "loading" });
    setTransfers({ state: "loading" });

    getAnalysis(date, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setAnalysis({ state: "ok", data });
      })
      .catch((error) => {
        if (!controller.signal.aborted) setAnalysis({ state: "error", error: error.message });
      });
    getSummary(date, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setSummary({ state: "ok", data });
      })
      .catch((error) => {
        if (!controller.signal.aborted) setSummary({ state: "error", error: summaryErrorText(error) });
      });
    // Phase 7: transfer suggestions load separately too; a failure never hides the table.
    getTransfers(date, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setTransfers({ state: "ok", data });
      })
      .catch((error) => {
        if (!controller.signal.aborted) setTransfers({ state: "error", error: summaryErrorText(error) });
      });
    return () => controller.abort();
  }, [date]);

  const result = analysis.state === "ok" && analysis.data.date === date ? analysis.data : null;
  const statusOrder = useMemo(() => (result ? Object.keys(result.status_counts) : []), [result]);
  const visibleRows = useMemo(
    () => (result ? sortRows(filterRows(result.rows, filters), statusOrder, sort.key, sort.reversed) : []),
    [result, filters, statusOrder, sort],
  );

  if (startup.state === "loading") {
    return <main><p>Connecting to the backend…</p></main>;
  }
  if (startup.state === "error") {
    return (
      <main>
        <h1>Inventory Rebalancing Agent</h1>
        <p className="error">{startup.error} Start the backend and reload this page.</p>
      </main>
    );
  }

  const { metadata, health } = startup;
  const categories = [...new Set(metadata.skus.map((s) => s.category))].sort();

  return (
    <main>
      <header>
        <h1>Inventory Rebalancing Agent</h1>
        <p className="muted">
          Backend {health.status}: {health.datasets_loaded} datasets loaded. All figures are
          calculated by the Python backend.
        </p>
        <DateControl
          value={date}
          min={metadata.analysis_start}
          max={metadata.analysis_end}
          onChange={setDate}
        />
      </header>

      {analysis.state === "loading" && <p>Loading analysis for {date}…</p>}
      {analysis.state === "error" && (
        <p className="error">Could not load the analysis for {date || "this date"}: {analysis.error}</p>
      )}
      {analysis.state === "idle" && <p className="muted">Choose a date to see the analysis.</p>}

      {result && (
        <>
          <StatusCards statusCounts={result.status_counts} dataQuality={result.data_quality} />
          <AiSummary summary={summary} />
          <CapacityContext depots={result.depots} />

          <section>
            <h2>Depot-SKU results for {result.date}</h2>
            <Filters
              filters={filters}
              onFiltersChange={setFilters}
              sort={sort}
              onSortChange={setSort}
              depots={metadata.depots}
              categories={categories}
              statuses={statusOrder}
            />
            <p className="showing">
              Showing {visibleRows.length} of {result.rows.length} rows.
              {filters.status === STATUS_FLAGGED &&
                ` ${HEALTHY} rows are hidden; choose "All statuses" to show them.`}
              {" "}"—" means the value is not available.
            </p>
            <InventoryTable rows={visibleRows} openKey={openKey} onToggle={setOpenKey} />
          </section>

          <TransferSuggestions transfers={transfers} date={date} />
        </>
      )}
    </main>
  );
}
