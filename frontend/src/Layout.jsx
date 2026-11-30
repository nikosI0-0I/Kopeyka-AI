import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  ArrowLeftRight,
  CalendarDays,
  PieChart,
  Sparkles,
  Shield,
  LogOut,
  Menu,
  X,
  ChevronDown,
} from "lucide-react";
import { useAuth } from "./auth";
import { api, setWorkspace } from "./api";
import { ErrorMessage } from "./components";
const links = [
  ["/dashboard", "Overview", LayoutDashboard],
  ["/transactions", "Transactions", ArrowLeftRight],
  ["/calendar", "Calendar", CalendarDays],
  ["/budgets", "Budgets", PieChart],
  ["/assistant", "AI assistant", Sparkles],
];
export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const [workspace, selectWorkspace] = useState(String(user.id));
  const [users, setUsers] = useState([]);
  const location = useLocation();
  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);
  useEffect(() => {
    if (user.role === "admin")
      api("/admin/users?limit=200")
        .then(setUsers)
        .catch((err) => setError(err.message));
  }, [user.role]);
  const name =
    workspace === String(user.id)
      ? "Personal workspace"
      : users.find((u) => String(u.id) === workspace)?.full_name ||
        "Selected workspace";
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="mobile-top">
        <Link className="brand" to="/dashboard">
          <span className="brand-mark">k</span>kopeyka
          <span className="brand-ai">AI</span>
        </Link>
        <button
          className="icon-button"
          aria-label={open ? "Close navigation" : "Open navigation"}
          aria-expanded={open}
          aria-controls="sidebar"
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
      </header>
      {open && (
        <button
          className="nav-scrim"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <aside id="sidebar" className={"sidebar " + (open ? "is-open" : "")}>
        <Link className="brand" to="/dashboard">
          <span className="brand-mark">k</span>
          <span>
            kopeyka<span className="brand-ai">AI</span>
          </span>
        </Link>
        <div className="workspace-label">
          <span className="workspace-dot" />
          <div>
            <strong>{name}</strong>
            <small>
              {user.role === "admin"
                ? "Administrator access"
                : "Your money, in one place"}
            </small>
          </div>
        </div>
        <p className="nav-label">WORKSPACE</p>
        <nav aria-label="Main navigation">
          {links.map(([path, label, Icon]) => (
            <NavLink key={path} to={path}>
              <Icon size={19} />
              {label}
              {path === "/assistant" && <span className="nav-badge">AI</span>}
            </NavLink>
          ))}
          {user.role === "admin" && (
            <NavLink to="/admin">
              <Shield size={19} />
              Admin Panel
            </NavLink>
          )}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <Sparkles size={18} />
            <p>
              Small steps.
              <br />
              <strong>Stronger financial habits.</strong>
            </p>
          </div>
          <div className="profile">
            <span className="avatar">
              {user.full_name
                .split(" ")
                .slice(0, 2)
                .map((n) => n[0])
                .join("")}
            </span>
            <div>
              <strong>{user.full_name}</strong>
              <small>{user.email}</small>
            </div>
            <button
              className="icon-button"
              aria-label="Sign out"
              title="Sign out"
              onClick={async () => {
                try {
                  await logout();
                } catch (err) {
                  setError("Sign out failed: " + err.message);
                }
              }}
            >
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <div className="topbar">
          <span>
            <span className="crumb">My finances</span>
            <span className="crumb-slash">/</span>
            {links.find(([path]) => path === location.pathname)?.[1] ||
              "Admin Panel"}
          </span>
          {user.role === "admin" ? (
            <label className="workspace-select">
              Viewing
              <select
                aria-label="Select workspace"
                value={workspace}
                onChange={(event) => {
                  selectWorkspace(event.target.value);
                  setWorkspace(Number(event.target.value));
                }}
              >
                {!users.length && (
                  <option value={user.id}>{user.full_name}</option>
                )}
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.full_name}
                    {u.id === user.id ? " (you)" : ""}
                  </option>
                ))}
              </select>
              <ChevronDown size={14} />
            </label>
          ) : (
            <span className="topbar-date">
              {new Date().toLocaleDateString("en-GB", {
                day: "numeric",
                month: "long",
                year: "numeric",
              })}
            </span>
          )}
        </div>
        <main id="main">
          <ErrorMessage>{error}</ErrorMessage>
          <Outlet
            key={workspace}
            context={{
              workspace,
              name,
              selectWorkspace: (id) => {
                selectWorkspace(String(id));
                setWorkspace(id);
              },
            }}
          />
        </main>
        <footer className="workspace-footer">
          <span>KOPEYKA AI</span>
          <span>A little more in control.</span>
        </footer>
      </div>
    </div>
  );
}
