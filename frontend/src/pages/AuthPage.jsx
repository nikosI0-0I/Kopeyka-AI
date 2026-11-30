import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ShieldCheck, Sparkles } from "lucide-react";
import { useAuth } from "../auth";
import { ErrorMessage, Field } from "../components";
export default function AuthPage({ register = false }) {
  const auth = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (auth.user) return <Navigate to="/dashboard" replace />;
  async function submit(event) {
    event.preventDefault();
    setError("");
    const values = Object.fromEntries(new FormData(event.currentTarget));
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email))
      return setError("Enter a valid email address.");
    if (register && values.full_name.trim().length < 2)
      return setError("Enter your full name.");
    if (
      register &&
      (values.password.length < 10 ||
        new TextEncoder().encode(values.password).length > 72)
    )
      return setError(
        "Use at least 10 characters and no more than 72 UTF-8 bytes for your password.",
      );
    if (register && values.password !== values.confirm)
      return setError("Your passwords do not match.");
    if (!values.password) return setError("Enter your password.");
    setBusy(true);
    try {
      if (register)
        await auth.register({
          email: values.email,
          password: values.password,
          full_name: values.full_name.trim(),
        });
      else await auth.login(values.email, values.password);
      navigate(location.state?.from || "/dashboard", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth-page">
      <section className="auth-story">
        <Link className="brand" to="/login">
          <span className="brand-mark">k</span>
          <span>
            kopeyka<span className="brand-ai">AI</span>
          </span>
        </Link>
        <div className="story-content">
          <p className="eyebrow">A LITTLE CHANGE. A BIG DIFFERENCE.</p>
          <h1>
            Make room
            <br />
            for what
            <br />
            <em>matters.</em>
          </h1>
          <p>
            Your money, your plans, your own space.
            <br />A clearer financial life starts here.
          </p>
          <div className="orbit-art" aria-hidden="true">
            <div className="orbit-ring" />
            <span className="orbit-coin">k</span>
            <span className="orbit-spark">✦</span>
          </div>
        </div>
        <p className="story-footer">
          <ShieldCheck size={16} />
          Personal accounts. Private financial workspaces.
        </p>
      </section>
      <section className="auth-form-wrap">
        <div className="auth-form">
          <span className="small-icon">
            <Sparkles size={22} />
          </span>
          <p className="eyebrow">
            {register ? "YOUR NEXT CHAPTER" : "GOOD TO SEE YOU AGAIN"}
          </p>
          <h2>{register ? "Start with a little clarity." : "Welcome back."}</h2>
          <p className="muted">
            {register
              ? "Create your account and take the first step."
              : "Sign in to see the bigger picture."}
          </p>
          <form onSubmit={submit} noValidate>
            {register && (
              <Field
                label="Full name"
                name="full_name"
                autoComplete="name"
                required
                minLength={2}
                maxLength={100}
                placeholder="Alex Morgan"
              />
            )}
            <Field
              label="Email address"
              name="email"
              type="email"
              autoComplete="email"
              required
              placeholder="you@example.com"
            />
            <Field
              label="Password"
              name="password"
              type="password"
              autoComplete={register ? "new-password" : "current-password"}
              required
              placeholder={
                register ? "At least 10 characters" : "Enter your password"
              }
            />
            {register && (
              <Field
                label="Confirm password"
                name="confirm"
                type="password"
                autoComplete="new-password"
                required
                placeholder="Enter your password again"
              />
            )}
            <ErrorMessage>{error}</ErrorMessage>
            <button
              className="primary auth-submit"
              disabled={busy}
              type="submit"
            >
              {busy ? "Please wait…" : register ? "Create account" : "Sign in"}
            </button>
          </form>
          <p className="auth-switch">
            {register ? "Already have an account?" : "New to Kopeyka?"}{" "}
            <Link to={register ? "/login" : "/register"}>
              {register ? "Sign in" : "Create an account"}
            </Link>
          </p>
          <p className="auth-note">
            Your workspace starts with 11 everyday categories.
            <br />
            No bank connection required.
          </p>
        </div>
      </section>
    </main>
  );
}
