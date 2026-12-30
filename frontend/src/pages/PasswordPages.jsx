import { useState } from "react";
import { requestPasswordReset, resetPassword } from "../api/account";
import Brand from "../components/Brand";
import "./auth.css";

const PASSWORD_HINT = "At least 8 characters, with a capital letter, a number and a symbol.";

function AuthCard({ title, subtitle, children }) {
  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="brand">
          <Brand />
        </div>
        <h1 className="auth-title">{title}</h1>
        <p className="auth-subtitle">{subtitle}</p>
        {children}
      </div>
    </div>
  );
}

export function ForgotPasswordPage({ onBack }) {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await requestPasswordReset(email.trim().toLowerCase());
      setSent(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard
      title="Reset your password"
      subtitle={
        sent
          ? "If that email has an account, a reset link is on its way. Check your spam folder too."
          : "Enter your email and we will send you a link to set a new password."
      }
    >
      {!sent && (
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label className="field-label" htmlFor="forgot-email">
              Email
            </label>
            <input
              id="forgot-email"
              className="input"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          {error && <p role="alert" className="alert-error">{error}</p>}
          <button type="submit" className="btn-primary" disabled={busy}>
            {busy ? "Sending..." : "Send reset link"}
          </button>
        </form>
      )}
      <p className="switch-row">
        <button type="button" className="link-btn" onClick={onBack}>
          Back to log in
        </button>
      </p>
    </AuthCard>
  );
}

export function ResetPasswordPage({ token, onDone }) {
  const [password, setPassword] = useState("");
  const [changed, setChanged] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await resetPassword(token, password);
      setChanged(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!token) {
    return (
      <AuthCard title="This link no longer works" subtitle="Reset links expire and can be used only once.">
        <button type="button" className="btn-primary" onClick={() => onDone("forgot")}>
          Get a new link
        </button>
      </AuthCard>
    );
  }

  if (changed) {
    return (
      <AuthCard title="Password changed" subtitle="Log in with your new password.">
        <button type="button" className="btn-primary" onClick={() => onDone("login")}>
          Go to log in
        </button>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Choose a new password" subtitle={PASSWORD_HINT}>
      <form onSubmit={handleSubmit}>
        <div className="field">
          <label className="field-label" htmlFor="reset-password">
            New password
          </label>
          <input
            id="reset-password"
            className="input"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        {error && <p role="alert" className="alert-error">{error}</p>}
        <button type="submit" className="btn-primary" disabled={busy}>
          {busy ? "Saving..." : "Save new password"}
        </button>
      </form>
      <p className="switch-row">
        <button type="button" className="link-btn" onClick={() => onDone("login")}>
          Cancel
        </button>
      </p>
    </AuthCard>
  );
}
