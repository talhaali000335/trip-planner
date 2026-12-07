import { useState } from "react";
import { createTrip } from "../api.js";

const today = new Date().toISOString().slice(0, 10);

export default function Plan({ onStarted }) {
  const [f, setF] = useState({
    origin: "", destination: "", start_date: "", end_date: "", flexible_days: 0,
    budget_usd: 1500, travelers: 1, style: "balanced", notes: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      const trip = await createTrip({
        ...f, flexible_days: Number(f.flexible_days), budget_usd: Number(f.budget_usd), travelers: Number(f.travelers),
      });
      onStarted(trip.id);
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }

  return (
    <form className="card grid" onSubmit={submit}>
      <h2>Plan your trip</h2>
      <label>From<input value={f.origin} onChange={set("origin")} required maxLength={80} placeholder="Lahore" /></label>
      <label>To<input value={f.destination} onChange={set("destination")} required maxLength={80} placeholder="Istanbul" /></label>
      <label>Start date<input type="date" min={today} value={f.start_date} onChange={set("start_date")} required /></label>
      <label>End date<input type="date" min={f.start_date || today} value={f.end_date} onChange={set("end_date")} required /></label>
      <label>Flexible dates: ± {f.flexible_days} days
        <input type="range" min="0" max="7" value={f.flexible_days} onChange={set("flexible_days")} />
        <small>The date agent picks the cheapest, driest start date in this range.</small>
      </label>
      <label>Total budget (USD)<input type="number" min="1" max="100000" value={f.budget_usd} onChange={set("budget_usd")} required /></label>
      <label>Travelers<input type="number" min="1" max="9" value={f.travelers} onChange={set("travelers")} required /></label>
      <label>Style
        <select value={f.style} onChange={set("style")}>
          <option value="cheap">Cheapest (hostels, guesthouses, lowest fares)</option>
          <option value="balanced">Balanced</option>
          <option value="comfort">Comfort (hotels)</option>
        </select>
      </label>
      <label className="wide">Notes (optional)<textarea maxLength={500} rows={3} value={f.notes} onChange={set("notes")}
        placeholder="e.g. vegetarian food, love museums" /></label>
      {error && <p className="error wide">{error}</p>}
      <button className="primary wide" disabled={busy}>{busy ? "Starting agents…" : "Plan my trip"}</button>
    </form>
  );
}
