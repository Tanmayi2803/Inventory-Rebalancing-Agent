import { dataQualityText, statusClass } from "../format.js";

// Counts come straight from the backend's status_counts; the browser never recounts.
export default function StatusCards({ statusCounts, dataQuality }) {
  return (
    <section>
      <div className="cards">
        {Object.entries(statusCounts).map(([status, count]) => (
          <div key={status} className={`card ${statusClass(status)}`}>
            <div className="card-count">{count}</div>
            <div className="card-label">{status}</div>
          </div>
        ))}
      </div>
      <p className="muted">{dataQualityText(dataQuality)}</p>
    </section>
  );
}
