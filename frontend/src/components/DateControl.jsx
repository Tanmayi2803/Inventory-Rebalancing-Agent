// Date picker limited to the range the backend reports in /api/metadata.
export default function DateControl({ value, min, max, onChange }) {
  return (
    <label className="date-control">
      Analysis date (end of day){" "}
      <input
        type="date"
        value={value}
        min={min}
        max={max}
        onChange={(event) => onChange(event.target.value)}
      />
      <span className="muted">
        {" "}
        Available: {min} to {max}
      </span>
    </label>
  );
}
