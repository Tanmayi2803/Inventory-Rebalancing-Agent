import { SEVERITY_ORDER, SORT_OPTIONS, STATUS_ALL, STATUS_FLAGGED } from "../tableLogic.js";

// Filter and sort controls. Option lists come from the metadata and the
// response (depots, categories, statuses), not from lists kept in the browser.
export default function Filters({ filters, onFiltersChange, sort, onSortChange, depots, categories, statuses }) {
  const set = (name, value) => onFiltersChange({ ...filters, [name]: value });

  return (
    <section className="filters">
      <label>
        Depot{" "}
        <select value={filters.depot} onChange={(e) => set("depot", e.target.value)}>
          <option value="">All depots</option>
          {depots.map((d) => (
            <option key={d.depot_id} value={d.depot_id}>
              {d.depot_id} {d.city}
            </option>
          ))}
        </select>
      </label>
      <label>
        Category{" "}
        <select value={filters.category} onChange={(e) => set("category", e.target.value)}>
          <option value="">All categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </label>
      <label>
        Main status{" "}
        <select value={filters.status} onChange={(e) => set("status", e.target.value)}>
          <option value={STATUS_FLAGGED}>All except Healthy / Normal</option>
          <option value={STATUS_ALL}>All statuses</option>
          {statuses.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </label>
      <label>
        Severity{" "}
        <select value={filters.severity} onChange={(e) => set("severity", e.target.value)}>
          <option value="">All severities</option>
          {SEVERITY_ORDER.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </label>
      <label>
        <input type="checkbox" checked={filters.exposure} onChange={(e) => set("exposure", e.target.checked)} />{" "}
        Potential shelf-life exposure
      </label>
      <label>
        <input type="checkbox" checked={filters.overdue} onChange={(e) => set("overdue", e.target.checked)} />{" "}
        Has overdue order
      </label>
      <label>
        <input type="checkbox" checked={filters.warning} onChange={(e) => set("warning", e.target.checked)} />{" "}
        Has data-quality warning
      </label>
      <label>
        Sort by{" "}
        <select value={sort.key} onChange={(e) => onSortChange({ ...sort, key: e.target.value })}>
          {SORT_OPTIONS.map((o) => (
            <option key={o.key} value={o.key}>
              {o.label}
            </option>
          ))}
        </select>
      </label>
      <button type="button" onClick={() => onSortChange({ ...sort, reversed: !sort.reversed })}>
        {sort.reversed ? "Reversed order ↺" : "Reverse order"}
      </button>
    </section>
  );
}
