import {
  MISSING,
  closingStockDisplay,
  formatDays,
  formatPercent,
  formatQuantity,
  warningLabel,
} from "../format.js";

function Item({ label, children }) {
  return (
    <div className="item">
      <span className="item-label">{label}</span> {children}
    </div>
  );
}

// Everything here is a value the backend already calculated.
export default function RowDetail({ row }) {
  const closing = closingStockDisplay(row);

  return (
    <div className="row-detail">
      <div className="detail-grid">
        <div>
          <h3>Demand</h3>
          <Item label="Units demanded:">{formatQuantity(row.units_demanded)}</Item>
          <Item label="Units sold:">{formatQuantity(row.units_sold)}</Item>
          <Item label="Unmet demand:">{formatQuantity(row.unmet_demand)}</Item>
          <Item label="Unmet-demand rate:">{formatPercent(row.unmet_demand_rate_pct)}</Item>
          <Item label="Average daily demand:">{formatQuantity(row.average_daily_demand)}</Item>
          <Item label="Demand window:">
            {row.demand_window_days === null ? "Not enough history" : `${row.demand_window_days} days`}
          </Item>
          <Item label="Valid demand observations:">{row.demand_observation_count}</Item>
        </div>
        <div>
          <h3>Stock</h3>
          <Item label="Closing stock:">
            {closing.value}
            {closing.tag && <span className="tag tag-warning"> {closing.tag}</span>}
          </Item>
          <Item label="Days of cover:">{formatDays(row.days_of_cover)}</Item>
          <Item label="Target stock (30 days):">{formatQuantity(row.target_stock)}</Item>
          <Item label="Excess stock:">{formatQuantity(row.excess_stock)}</Item>
          <Item label="Stated shelf life:">{row.shelf_life_days} days</Item>
          <Item label="Cover as % of stated shelf life:">{formatPercent(row.cover_to_shelf_life_pct)}</Item>
          {row.potential_shelf_life_exposure && (
            <div className="tag tag-warning">Potential shelf-life exposure</div>
          )}
        </div>
        <div>
          <h3>Data-quality warnings</h3>
          {row.data_quality_warnings.length === 0 ? (
            <p className="muted">None</p>
          ) : (
            <ul>
              {row.data_quality_warnings.map((code) => (
                <li key={code}>{warningLabel(code)}</li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <h3>Projection ({row.risk_horizon_days}-day risk horizon)</h3>
      {row.projected_stockout_date && (
        <p>
          Projected stockout date: <strong>{row.projected_stockout_date}</strong> (stock before that
          day's planned receipts reaches 0 or below)
        </p>
      )}
      {row.projection.length === 0 ? (
        <p className="muted">No projection: closing stock or average daily demand is not available.</p>
      ) : (
        <table className="compact">
          <thead>
            <tr>
              <th>Date</th>
              <th>Forecast demand</th>
              <th>Planned receipts (not guaranteed)</th>
              <th>Stock before receipt</th>
              <th>Projected end-of-day stock</th>
            </tr>
          </thead>
          <tbody>
            {row.projection.map((day) => (
              <tr key={day.date}>
                <td>{day.date}</td>
                <td>{formatQuantity(day.forecast_demand)}</td>
                <td>{formatQuantity(day.planned_receipts)}</td>
                <td>{formatQuantity(day.stock_before_receipt)}</td>
                <td>{formatQuantity(day.projected_eod_stock)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h3>Planned receipts (not guaranteed)</h3>
      {row.planned_receipts.length === 0 ? (
        <p className="muted">None known on this date.</p>
      ) : (
        <table className="compact">
          <thead>
            <tr>
              <th>PO</th>
              <th>Expected arrival</th>
              <th>Quantity</th>
            </tr>
          </thead>
          <tbody>
            {row.planned_receipts.map((po) => (
              <tr key={po.po_id}>
                <td>{po.po_id}</td>
                <td>{po.expected_arrival_date}</td>
                <td>{po.quantity}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="muted">
        Only planned receipts expected inside the risk horizon are added to the projection.
      </p>

      <h3>Overdue / unconfirmed orders (not counted as available stock)</h3>
      {row.overdue_orders.length === 0 ? (
        <p className="muted">None.</p>
      ) : (
        <table className="compact">
          <thead>
            <tr>
              <th>PO</th>
              <th>Order date</th>
              <th>Expected arrival</th>
              <th>Quantity</th>
              <th>Days overdue</th>
              <th>Label</th>
            </tr>
          </thead>
          <tbody>
            {row.overdue_orders.map((po) => (
              <tr key={po.po_id}>
                <td>{po.po_id}</td>
                <td>{po.order_date}</td>
                <td>{po.expected_arrival_date}</td>
                <td>{po.quantity}</td>
                <td>{po.days_overdue ?? MISSING}</td>
                <td>{po.overdue_label}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
