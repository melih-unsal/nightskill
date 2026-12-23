import { NavLink, Outlet } from "react-router-dom";
import { useEffect, useState } from "react";
import { api } from "../api";

const links = [
  ["/", "Runs"],
  ["/live", "Live"],
  ["/timeline", "Timeline"],
  ["/memory", "Memory"],
  ["/learned", "Learned"],
  ["/tools", "Tools"],
  ["/cost", "Cost"],
  ["/settings", "Settings"],
] as const;

export default function Layout() {
  const [health, setHealth] = useState<{ ok: boolean; providers: string[] } | null>(null);
  useEffect(() => {
    api.get("/api/health").then(setHealth).catch(() => setHealth({ ok: false, providers: [] }));
  }, []);
  return (
    <div className="shell">
      <header className="topbar">
        <NavLink to="/" className="brand">
          <img src="/logo.svg" alt="" width={26} height={26} />
          <span>nightskill</span>
        </NavLink>
        <nav>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="health" title="API health and enabled model providers">
          <span className={`dot ${health?.ok ? "ok" : "bad"}`} />
          {health ? (health.providers.length ? health.providers.join(", ") : "no model provider") : "..."}
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
