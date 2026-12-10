import { formatInr, formatQuantity, transferTimingLabel } from "../format.js";

// Phase 7 (stretch goal). Every suggestion, quantity and reason comes from
// Python (/api/transfers). This panel only displays them.
export default function TransferSuggestions({ transfers, date }) {
  let body;
  if (transfers.state === "loading") {
    body = <p className="muted">Loading transfer suggestions…</p>;
  } else if (transfers.state === "error") {
    body = (
      <>
        <p className="error">Transfer suggestions could not be loaded: {transfers.error}</p>
        <p className="muted">The analysis on this page is not affected.</p>
      </>
    );
  } else if (transfers.state === "ok" && transfers.data.date === date) {
    const { suggestions, receivers_total, receivers_with_same_sku_donor } = transfers.data;
    body = (
      <>
        <p className="muted">
          {receivers_total} Stockout / Stockout Risk rows; {receivers_with_same_sku_donor} have the
          same SKU in Overstock at another depot.
        </p>
        {suggestions.length === 0 ? (
          <p className="muted">No transfer suggestions for this date under the initial assumptions.</p>
        ) : (
          <table className="compact">
            <thead>
              <tr>
                <th>#</th>
                <th>SKU</th>
                <th>From → To</th>
                <th>Quantity</th>
                <th>Lead time and arrival</th>
                <th>Timing</th>
                <th>Cost</th>
                <th>Reason (Python)</th>
              </tr>
            </thead>
            <tbody>
              {suggestions.map((s) => (
                <tr key={`${s.from_depot_id}-${s.to_depot_id}-${s.sku_id}`}>
                  <td>{s.rank}</td>
                  <td>
                    {s.sku_id} {s.sku_name}
                  </td>
                  <td>
                    {s.from_depot_id} {s.from_city} → {s.to_depot_id} {s.to_city}
                  </td>
                  <td>
                    {s.quantity_units} units ({s.cases} cases of {s.case_size})
                  </td>
                  <td>
                    {s.transfer_lead_time_days} {s.transfer_lead_time_days === 1 ? "day" : "days"}, arrives{" "}
                    {s.arrival_date}
                  </td>
                  <td>{transferTimingLabel(s.timing)}</td>
                  <td>
                    {formatInr(s.total_cost_inr)} ({formatQuantity(s.quantity_units)} × {formatInr(s.cost_per_unit_inr)})
                  </td>
                  <td className="reason">{s.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </>
    );
  } else {
    body = null;
  }

  return (
    <section className="summary">
      <h2>Suggested transfers (stretch goal)</h2>
      <p className="notice">
        For planner review only. These suggestions are based on initial assumptions, not on rules
        from the decision reference, and they do not change any status or number shown above.
      </p>
      <p className="muted">
        Assumptions: the donor is the same SKU in Overstock at another depot and gives only stock
        above its 30-day target; the receiver is in Stockout or Stockout Risk and is filled up to
        its 30-day target; whole cases only; most urgent receiver first, then the fastest and
        cheapest route. Planned receipts are not guaranteed and overdue or unconfirmed orders are
        not counted as stock. Depot capacity is not used.
      </p>
      {body}
    </section>
  );
}
