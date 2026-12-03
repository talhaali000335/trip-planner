import { useState } from "react";
import { isLoggedIn, logout } from "./api.js";
import AuthGate from "./screens/AuthGate.jsx";
import Plan from "./screens/Plan.jsx";
import Workspace from "./screens/Workspace.jsx";
import MyTrip from "./screens/MyTrip.jsx";

const TABS = [["plan", "1 · Plan"], ["workspace", "2 · Agent workspace"], ["trip", "3 · My trips"]];

export default function App() {
  const [authed, setAuthed] = useState(isLoggedIn());
  const [screen, setScreen] = useState("plan");
  const [tripId, setTripId] = useState(null);

  if (!authed) return <AuthGate onDone={() => setAuthed(true)} />;

  const open = (id, to) => { setTripId(id); setScreen(to); };

  return (
    <div className="app">
      <header>
        <h1>✈️ AI Trip Planner</h1>
        <nav>
          {TABS.map(([key, label]) => (
            <button key={key} className={screen === key ? "tab active" : "tab"}
              disabled={key === "workspace" && !tripId} onClick={() => setScreen(key)}>{label}</button>
          ))}
        </nav>
        <button className="link" onClick={() => { logout(); setAuthed(false); }}>Log out</button>
      </header>
      <main>
        {screen === "plan" && <Plan onStarted={(id) => open(id, "workspace")} />}
        {screen === "workspace" && tripId && <Workspace tripId={tripId} onDone={(id) => open(id, "trip")} />}
        {screen === "trip" && <MyTrip selectedId={tripId} onSelect={setTripId} onWorkspace={(id) => open(id, "workspace")} />}
      </main>
    </div>
  );
}
