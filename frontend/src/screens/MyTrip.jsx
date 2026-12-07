import { useEffect, useState } from "react";
import { deleteTrip, getTrip, listTrips } from "../api.js";
import { Budget, FlightCard, StayCard, WeatherStrip } from "./parts.jsx";

export default function MyTrip({ selectedId, onSelect, onWorkspace }) {
  const [trips, setTrips] = useState([]);
  const [trip, setTrip] = useState(null);
  const [error, setError] = useState("");

  const refresh = () => listTrips().then(setTrips).catch((e) => setError(e.message));
  useEffect(() => { refresh(); }, []);
  useEffect(() => {
    if (!selectedId) return setTrip(null);
    getTrip(selectedId).then(setTrip).catch((e) => setError(e.message));
  }, [selectedId]);

  async function remove(id) {
    if (!window.confirm("Delete this trip?")) return;
    await deleteTrip(id);
    if (id === selectedId) onSelect(null);
    refresh();
  }

  function download() {
    const blob = new Blob([JSON.stringify(trip.result, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `trip-${trip.request.destination}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const r = trip?.result;
  return (
    <div className="split">
      <aside className="card">
        <h3>Saved trips</h3>
        {error && <p className="error">{error}</p>}
        {trips.length === 0 && <p className="muted">No trips yet.</p>}
        <ul className="trips">
          {trips.map((t) => (
            <li key={t.id} className={t.id === selectedId ? "active" : ""}>
              <button className="link" onClick={() => (t.status === "completed" ? onSelect(t.id) : onWorkspace(t.id))}>
                {t.request.destination} · {t.request.start_date}
              </button>
              <span className={`pill ${t.status}`}>{t.status.replace("_", " ")}</span>
              <button className="link danger" onClick={() => remove(t.id)} aria-label="Delete trip">✕</button>
            </li>
          ))}
        </ul>
      </aside>
      <section className="stack">
        {!r && <div className="card"><p className="muted">Select a completed trip to see your itinerary.</p></div>}
        {r && (
          <>
            <div className="card">
              <h2>{trip.request.origin} → {trip.request.destination}</h2>
              <p className="muted">{r.window.start_date} → {r.window.end_date} · {trip.request.travelers} traveler(s)</p>
              <p>{r.plan.summary}</p>
              {r.issues?.map((i) => <p className="error" key={i}>{i}</p>)}
              <div className="row">
                <button onClick={() => window.print()}>Print / PDF</button>
                <button onClick={download}>Download JSON</button>
              </div>
            </div>
            <div className="card"><h3>Day by day</h3>
              <ol>{r.plan.daily_plan.map((d, i) => <li key={i}>{d}</li>)}</ol></div>
            <div className="card"><h3>Your picks</h3><div className="cards">
              <FlightCard f={r.selected.flight} selected /><StayCard h={r.selected.hotel} selected /></div></div>
            <div className="card"><h3>Budget</h3><Budget b={r.budget} /></div>
            {r.plan.cheaper_alternative_note && <div className="card"><h3>Ways to spend less</h3><p>{r.plan.cheaper_alternative_note}</p></div>}
            {r.weather && <div className="card"><h3>Weather</h3><WeatherStrip weather={r.weather} /></div>}
          </>
        )}
      </section>
    </div>
  );
}
