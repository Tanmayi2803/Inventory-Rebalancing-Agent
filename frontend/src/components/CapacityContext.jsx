import { MISSING, formatPercent, formatQuantity } from "../format.js";

// Depot capacity is context only: it never changes a SKU's status.
// No 80/90/100% warning bands (decision reference 7).
export default function CapacityContext({ depots }) {
  return (
    <section>
      <h2>Depot capacity (context only)</h2>
      <table className="compact">
        <thead>
          <tr>
            <th>Depot</th>
            <th>Storage capacity</th>
            <th>Known closing stock</th>
            <th>Utilisation</th>
            <th>Reconstructed SKUs</th>
            <th>Missing SKUs</th>
          </tr>
        </thead>
        <tbody>
          {depots.map((d) => (
            <tr key={d.depot_id}>
              <td>
                {d.depot_id} {d.city}
              </td>
              <td>{d.storage_capacity_units}</td>
              <td>{d.known_closing_stock === null ? MISSING : formatQuantity(d.known_closing_stock)}</td>
              <td>
                {d.capacity_status === "complete" ? (
                  formatPercent(d.capacity_utilisation_pct)
                ) : (
                  <span className="tag tag-warning">Incomplete</span>
                )}
              </td>
              <td>{d.reconstructed_sku_count}</td>
              <td>{d.missing_sku_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
