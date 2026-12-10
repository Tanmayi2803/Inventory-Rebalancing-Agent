// Display formatting only. The backend sends unrounded numbers (P4-3);
// rounding here is for reading and is never used for filtering or sorting.
// A missing value (null) is shown as a dash, never as 0.

export const MISSING = "—";

function rounded(value, decimals) {
  let text = Number(value).toFixed(decimals);
  if (text.includes(".")) text = text.replace(/0+$/, "").replace(/\.$/, "");
  return text === "-0" ? "0" : text;
}

/** Stock and demand quantities: up to 2 decimals. */
export function formatQuantity(value) {
  return value === null || value === undefined ? MISSING : rounded(value, 2);
}

/** Days of cover: up to 1 decimal. */
export function formatDays(value) {
  return value === null || value === undefined ? MISSING : rounded(value, 1);
}

/** Percentages: up to 1 decimal, with a % sign. */
export function formatPercent(value) {
  return value === null || value === undefined ? MISSING : `${rounded(value, 1)}%`;
}

/**
 * Closing stock with its source. Reconstructed stock is tagged and never shown
 * as observed; a missing inventory row is shown as missing, not as 0.
 */
export function closingStockDisplay(row) {
  switch (row.closing_source) {
    case "observed":
      return { value: formatQuantity(row.closing_stock), tag: null };
    case "reconstructed":
      return { value: formatQuantity(row.closing_stock), tag: "Reconstructed" };
    case "missing_record":
      return { value: MISSING, tag: "Missing inventory row" };
    case "unavailable":
      return { value: MISSING, tag: "Not available (blank, cannot be rebuilt)" };
    default: // null: conflicting inventory rows on this date
      return { value: MISSING, tag: "Conflicting rows" };
  }
}

/** "1 row" / "2 rows": a count with the right singular or plural noun. */
export function countOf(count, singular, plural) {
  return `${count} ${count === 1 ? singular : plural}`;
}

/** The data-quality line shown under the status cards. */
export function dataQualityText(dq) {
  return (
    `Data quality: ${countOf(dq.exact_duplicate_rows_removed_total, "exact duplicate row", "exact duplicate rows")} ` +
    `removed in total (${dq.exact_duplicate_rows_on_date} on this date); ` +
    `${countOf(dq.conflicting_keys, "conflicting date-depot-SKU key", "conflicting date-depot-SKU keys")}; ` +
    `${countOf(dq.reconstructed_closing_rows_on_date, "closing stock", "closing stocks")} reconstructed on this date.`
  );
}

/**
 * Message for the summary panel when /api/summary fails. A network failure
 * reads "network error." (the page's other calls may have worked); an HTTP
 * error keeps the backend's own message.
 */
export function summaryErrorText(error) {
  return error.isNetworkError ? "network error." : error.message;
}

const WARNING_LABELS = {
  missing_inventory_record: "Missing inventory record on this date",
  reconstructed_closing_stock: "Closing stock reconstructed (opening + received − sold)",
  closing_stock_unavailable: "Closing stock blank and could not be reconstructed",
  conflicting_inventory_rows: "Conflicting inventory rows on this date",
  closing_stock_identity_mismatch: "Closing stock does not match opening + received − sold",
};

/** Readable text for a data-quality warning code; unknown codes are shown as sent. */
export function warningLabel(code) {
  return WARNING_LABELS[code] ?? code;
}

/** A CSS class name for a status badge, e.g. "Stockout Risk" -> "status-stockout-risk". */
export function statusClass(status) {
  return `status-${status.toLowerCase().replace(/[^a-z]+/g, "-").replace(/-$/, "")}`;
}

// Phase 7: the backend's timing codes, in planner wording.
const TIMING_LABELS = {
  arrives_in_time: "Arrives on or before the projected stockout date",
  arrives_after_projected_stockout: "Arrives after the projected stockout date",
  receiver_already_in_stockout: "Receiver already in stockout",
};

/** Readable label for a transfer timing code; unknown codes pass through. */
export function transferTimingLabel(code) {
  return TIMING_LABELS[code] ?? code;
}

/** Rupee amount with 2 decimals, e.g. 488.4 -> "₹488.40". The value comes from Python. */
export function formatInr(value) {
  if (value === null || value === undefined) return MISSING;
  return `₹${value.toFixed(2)}`;
}
