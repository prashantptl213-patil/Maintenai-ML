/**
 * App shell: a slim sidebar (brand, five links, API status) and the page.
 */
import { Activity, Gauge, Home, ListChecks, RefreshCw, Workflow, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { api } from "../lib/api";
import { clearReportCache, useApi } from "../lib/useApi";

const NAV: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/", label: "Overview", icon: Home },
  { to: "/predict", label: "Check a machine", icon: Gauge },
  { to: "/batch", label: "Check a fleet", icon: ListChecks },
  { to: "/monitoring", label: "History", icon: Activity },
  { to: "/pipeline", label: "How it was built", icon: Workflow },
];

function ApiStatus() {
  const ready = useApi(api.ready);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function reloadModel() {
    setBusy(true);
    setMessage(null);
    try {
      await api.reload();
      clearReportCache();
      setMessage("Model reloaded");
      ready.reload();
    } catch (err) {
      setMessage((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const online = Boolean(ready.data?.ready);
  const label = ready.loading && !ready.data ? "Connecting…" : online ? "Model online" : "Model offline";

  return (
    <div className="api-status">
      <div className="api-line">
        <span className={`pulse ${online ? "on" : "off"}`} />
        <strong>{label}</strong>
        <button
          className="icon-btn"
          onClick={online ? reloadModel : ready.reload}
          disabled={busy}
          title={online ? "Reload a freshly trained model" : "Retry connection"}
          aria-label={online ? "Reload model" : "Retry connection"}
        >
          <RefreshCw size={14} className={busy ? "spin" : undefined} />
        </button>
      </div>
      <span className="api-sub">
        {online && ready.data ? `${ready.data.model} · ${ready.data.trained_at.slice(0, 10)}` : (ready.error ?? "")}
      </span>
      {message && <span className="api-sub">{message}</span>}
    </div>
  );
}

export function Layout() {
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <img src="/favicon.svg" alt="" width={30} height={30} />
          <span>MaintenAI</span>
        </div>
        <nav aria-label="Main">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              <Icon size={18} strokeWidth={2} />
              {label}
            </NavLink>
          ))}
        </nav>
        <ApiStatus />
      </aside>
      <main className="main">
        <div className="page">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
