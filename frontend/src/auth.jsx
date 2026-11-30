import { createContext, useContext, useEffect, useState } from "react";
import {
  Navigate,
  Outlet,
  useLocation,
  useOutletContext,
} from "react-router-dom";
import { api, getTokens, publicRequest, saveTokens, setWorkspace } from "./api";

const AuthContext = createContext(null);
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    const sync = () => {
      if (!getTokens()) {
        setUser(null);
        setWorkspace(null);
        setLoading(false);
      }
    };
    window.addEventListener("kopeyka-auth", sync);
    const storage = (event) => {
      if (event.key === "kopeyka.session") {
        sync();
        if (event.newValue) window.location.reload();
      }
    };
    window.addEventListener("storage", storage);
    if (getTokens())
      api("/users/me")
        .then((profile) => {
          if (live) {
            setUser(profile);
            setWorkspace(profile.id);
          }
        })
        .catch((err) => {
          if (live) setError(err.message);
        })
        .finally(() => {
          if (live) setLoading(false);
        });
    else setLoading(false);
    return () => {
      live = false;
      window.removeEventListener("kopeyka-auth", sync);
      window.removeEventListener("storage", storage);
    };
  }, []);
  async function login(email, password) {
    saveTokens(await publicRequest("/auth/login", { email, password }));
    const profile = await api("/users/me");
    setWorkspace(profile.id);
    setUser(profile);
    setError("");
  }
  async function register(values) {
    await publicRequest("/auth/register", values);
    await login(values.email, values.password);
  }
  async function logout() {
    const tokens = getTokens();
    if (tokens)
      await publicRequest("/auth/logout", {
        refresh_token: tokens.refresh_token,
      }).catch((err) => {
        if (err.status !== 401) throw err;
      });
    saveTokens(null);
    setUser(null);
    setWorkspace(null);
  }
  return (
    <AuthContext.Provider
      value={{ user, loading, error, login, register, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}
export const useAuth = () => useContext(AuthContext);
export function PrivateRoute({ admin = false }) {
  const { user, loading, error } = useAuth();
  const location = useLocation();
  const context = useOutletContext();
  if (loading)
    return (
      <div className="loading" role="status">
        Opening your workspaceâ€¦
      </div>
    );
  if (!user && error && getTokens())
    return (
      <div className="loading" role="alert">
        {error}
        <button onClick={() => window.location.reload()}>Try again</button>
      </div>
    );
  if (!user)
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  if (admin && user.role !== "admin")
    return <Navigate to="/dashboard" replace />;
  return <Outlet context={context} />;
}
