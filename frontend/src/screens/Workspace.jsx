import { useEffect, useState } from "react";
import { decide, getTrip } from "../api.js";
import { Budget, FlightCard, StayCard, WeatherStrip } from "./parts.jsx";

const DONE = ["completed", "rejected", "failed"];

export default function Workspace({ tripId, onDone }) {
  const [trip, setTrip] = useState(null);
  const [feedback, setFeedback] = useState("");
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let stop = false;
    async function tick() {
      try {
        const t = await getTrip(tripId);
        if (stop) return;
        setTrip(t);
        if (t.status === "completed") return onDone(t.id);
        if (DONE.includes(t.status)) return;
      } catch (e) { setError(e.message); }
      if (!stop) setTimeout(tick, 1500);
    }
    tick();
    return () => { stop = true; };
  }, [tripId, trip?.status === "awaiting_approval"]); // restart polling after a decision

  async function act(action) {
    setError("");
    try { await decide(tripId, action, feedback); setEditing(false); setFeedback(""); setTrip({ ...trip, status: "running" }); }
    catch (e) { setError(e.message); }
  }

  if (!trip) return <p>Loading…</p>;
  const p = trip.partial || {};
  const demo = (p.flights || []).some((f) => f.source === "mock");

  return (
    <div className="stack">
      <div className="card">
        <h2>{trip.request.origin} → {trip.request.destination}
          <span className={`pill ${trip.status}`}>{trip.status.replace("_", " ")}</span></h2>
        {demo && <p className="banner">Demo data: flights and stays are simulated. Connect a real provider in <code>mcp_server/providers.py</code>.</p>}
        <ol className="log">{trip.progress.map((l, i) => <li key={i}>{l}</li>)}</ol>
        {trip.error && <p className="error">{trip.error}</p>}
        {error && <p className="error">{error}</p>}
      </div>

      {p.window && <div className="card"><h3>Best dates</h3>
        <p>{p.window.start_date} → {p.window.end_date} ({p.window.nights} nights)
          {p.window.shifted_by ? `, shifted ${p.window.shifted_by > 0 ? "+" : ""}${p.window.shifted_by} days` : ""}
          , avg rain chance {p.window.avg_rain_chance}%</p></div>}
      {p.weather && <div className="card"><h3>Weather</h3><WeatherStrip weather={p.weather} /></div>}
      {p.flights && <div className="card"><h3>Flights</h3><div className="cards">
        {p.flights.slice(0, 4).map((f) => <FlightCard key={f.id} f={f} />)}</div></div>}
      {p.hotels && <div className="card"><h3>Stays</h3><div className="cards">
        {p.hotels.slice(0, 4).map((h) => <StayCard key={h.id} h={h} />)}</div></div>}

      {trip.status === "awaiting_approval" && trip.review && (
        <div className="card review">
          <h3>Your approval is needed</h3>
          {trip.review.issues?.length > 0 && <p className="error">Checker notes: {trip.review.issues.join("; ")}</p>}
          <p>{trip.review.plan.summary}</p>
          {trip.review.selected?.flight && <FlightCard f={trip.review.selected.flight} selected />}
          {trip.review.selected?.hotel && <StayCard h={trip.review.selected.hotel} selected />}
          <Budget b={trip.review.budget} />
          {editing && <textarea rows={3} maxLength={500} placeholder="What should change? e.g. cheaper hotel, fewer stops"
            value={feedback} onChange={(e) => setFeedback(e.target.value)} />}
          <div className="row">
            <button className="primary" onClick={() => act("approve")}
              disabled={!trip.review.selected?.flight}>Approve</button>
            {editing
              ? <button onClick={() => act("edit")}>Send changes</button>
              : <button onClick={() => setEditing(true)}>Edit</button>}
            <button className="danger" onClick={() => act("reject")}>Reject</button>
          </div>
        </div>
      )}
    </div>
  );
}
