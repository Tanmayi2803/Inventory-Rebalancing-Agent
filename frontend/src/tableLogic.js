// Filtering and sorting of the rows returned by /api/analysis.
// Display only: these functions never calculate or change a status,
// severity or number. They only choose which rows to show and in what order.

export const HEALTHY = "Healthy / Normal";

// Display order for severity (most serious first). Rows without a severity go last.
export const SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"];

// Main-status filter choices besides a single status.
export const STATUS_FLAGGED = "__flagged__"; // every status except Healthy / Normal
export const STATUS_ALL = "__all__";

export const DEFAULT_FILTERS = {
  depot: "",
  category: "",
  status: STATUS_FLAGGED,
  severity: "",
  exposure: false,
  overdue: false,
  warning: false,
};

export const SORT_OPTIONS = [
  { key: "status", label: "Status priority" },
  { key: "severity", label: "Severity" },
  { key: "unmet", label: "Unmet demand (largest first)" },
  { key: "cover", label: "Days of cover (smallest first)" },
];

export const DEFAULT_SORT = { key: "status", reversed: false };

export function filterRows(rows, filters) {
  return rows.filter((row) => {
    if (filters.depot && row.depot_id !== filters.depot) return false;
    if (filters.category && row.category !== filters.category) return false;
    if (filters.status === STATUS_FLAGGED && row.main_status === HEALTHY) return false;
    if (
      filters.status !== STATUS_FLAGGED &&
      filters.status !== STATUS_ALL &&
      row.main_status !== filters.status
    ) {
      return false;
    }
    if (filters.severity && row.severity !== filters.severity) return false;
    if (filters.exposure && row.potential_shelf_life_exposure !== true) return false;
    if (filters.overdue && row.overdue_orders.length === 0) return false;
    if (filters.warning && row.data_quality_warnings.length === 0) return false;
    return true;
  });
}

function rank(list, value) {
  const i = list.indexOf(value);
  return i === -1 ? list.length : i;
}

function isMissing(value) {
  return value === null || value === undefined;
}

// Compare two values in a direction (1 = ascending, -1 = descending).
// Missing values always go last, whichever the direction.
function compareValues(a, b, direction) {
  if (isMissing(a) && isMissing(b)) return 0;
  if (isMissing(a)) return 1;
  if (isMissing(b)) return -1;
  if (a < b) return -direction;
  if (a > b) return direction;
  return 0;
}

function compareIds(a, b) {
  return compareValues(a.depot_id, b.depot_id, 1) || compareValues(a.sku_id, b.sku_id, 1);
}

// statusOrder: the status names in the order the backend lists them in status_counts.
// Ties are always broken by depot, then SKU (ascending), whatever the direction.
export function sortRows(rows, statusOrder, sortKey, reversed = false) {
  const flip = reversed ? -1 : 1;
  const statusRank = (row) => rank(statusOrder, row.main_status);
  const severityRank = (row) => rank(SEVERITY_ORDER, row.severity);
  const severityOrMissing = (row) => (row.severity === null ? null : severityRank(row));

  const comparators = {
    // Status priority, then severity (Critical, High, Medium, Low, none).
    status: (a, b) =>
      flip * (statusRank(a) - statusRank(b)) || flip * (severityRank(a) - severityRank(b)),
    // Severity, then status priority. Rows without a severity go last.
    severity: (a, b) =>
      compareValues(severityOrMissing(a), severityOrMissing(b), flip) ||
      statusRank(a) - statusRank(b),
    unmet: (a, b) => compareValues(a.unmet_demand, b.unmet_demand, -flip),
    cover: (a, b) => compareValues(a.days_of_cover, b.days_of_cover, flip),
  };
  const compare = comparators[sortKey];
  return [...rows].sort((a, b) => compare(a, b) || compareIds(a, b));
}
