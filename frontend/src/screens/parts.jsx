export const money = (n, cur = "USD") =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: cur, maximumFractionDigits: 0 }).format(n);

export function FlightCard({ f, selected }) {
  return (
    <div className={selected ? "item selected" : "item"}>
      <strong>{f.airline}</strong> <span className="muted">{f.id}</span>
      <div>{f.depart}</div>
      <div className="muted">{f.stops === 0 ? "Non-stop" : `${f.stops} stop${f.stops > 1 ? "s" : ""}`} · {f.duration_hours}h</div>
      <div className="price">{money(f.price_total, f.currency)} <small>total</small></div>
    </div>
  );
}

export function StayCard({ h, selected }) {
  return (
    <div className={selected ? "item selected" : "item"}>
      <strong>{h.name}</strong> <span className="muted">{h.id}</span>
      <div className="muted">{h.type} · {h.location} · ★ {h.rating}</div>
      <div className="price">{money(h.price_per_night, h.currency)} <small>/ night / room</small></div>
    </div>
  );
}

export function WeatherStrip({ weather }) {
  return (
    <>
      {weather.basis !== "forecast" && <p className="muted">Typical conditions (based on last year's same dates).</p>}
      <div className="cards">
        {(weather.days || []).map((d) => (
          <div className="item small" key={d.date}>
            <strong>{d.date.slice(5)}</strong>
            <div>{Math.round(d.tmin_c)}° – {Math.round(d.tmax_c)}°C</div>
            <div className="muted">☔ {d.rain_chance ?? "?"}%</div>
          </div>
        ))}
      </div>
    </>
  );
}

export function Budget({ b }) {
  const rows = [["Flights", b.flights], ["Stay", b.stay], ["Food & local", b.food_and_local], ["Buffer (10%)", b.buffer]];
  return (
    <table className="budget">
      <tbody>
        {rows.map(([k, v]) => <tr key={k}><td>{k}</td><td>{money(v, b.currency)}</td></tr>)}
        <tr className="total"><td>Total</td><td>{money(b.total, b.currency)}</td></tr>
        <tr><td>Your budget</td><td>{money(b.budget, b.currency)}</td></tr>
        <tr className={b.within_budget ? "ok" : "over"}>
          <td>{b.within_budget ? "Remaining" : "Over budget by"}</td>
          <td>{money(Math.abs(b.remaining), b.currency)}</td>
        </tr>
      </tbody>
    </table>
  );
}
