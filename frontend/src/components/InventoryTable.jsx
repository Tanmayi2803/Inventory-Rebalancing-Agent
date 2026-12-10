import { Fragment } from "react";
import { MISSING, closingStockDisplay, formatDays, formatQuantity, statusClass } from "../format.js";
import RowDetail from "./RowDetail.jsx";

const COLUMN_COUNT = 9;

export default function InventoryTable({ rows, openKey, onToggle }) {
  return (
    <table className="inventory">
      <thead>
        <tr>
          <th></th>
          <th>Depot</th>
          <th>SKU</th>
          <th>Status</th>
          <th>Severity</th>
          <th>Closing stock</th>
          <th>Unmet demand</th>
          <th>Days of cover</th>
          <th>Reason (Python)</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => {
          const key = `${row.depot_id}/${row.sku_id}`;
          const open = key === openKey;
          const closing = closingStockDisplay(row);
          return (
            <Fragment key={key}>
              <tr className={open ? "open" : undefined}>
                <td>
                  <button type="button" onClick={() => onToggle(open ? null : key)} aria-expanded={open}>
                    {open ? "Hide" : "Details"}
                  </button>
                </td>
                <td>
                  {row.depot_id} {row.city}
                </td>
                <td>
                  {row.sku_id} {row.sku_name}
                </td>
                <td>
                  <span className={`badge ${statusClass(row.main_status)}`}>{row.main_status}</span>
                </td>
                <td>{row.severity ?? MISSING}</td>
                <td>
                  {closing.value}
                  {closing.tag && <span className="tag tag-warning"> {closing.tag}</span>}
                </td>
                <td>{formatQuantity(row.unmet_demand)}</td>
                <td>{formatDays(row.days_of_cover)}</td>
                <td className="reason">{row.reason}</td>
              </tr>
              {open && (
                <tr className="detail">
                  <td colSpan={COLUMN_COUNT}>
                    <RowDetail row={row} />
                  </td>
                </tr>
              )}
            </Fragment>
          );
        })}
      </tbody>
    </table>
  );
}
