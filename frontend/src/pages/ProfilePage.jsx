import { useCallback, useEffect, useState } from "react";
import { changePassword, deleteAccount, fetchAccount } from "../api/account";
import { downloadResearchData } from "../api/learn";
import { useConfirm } from "../components/confirm-context";
import {
  getTextSize,
  getTheme,
  setTextSize,
  setTheme,
  TEXT_SIZES,
  THEMES,
  TOUR_KEY,
  writeSetting,
} from "../settings";
import "./auth.css";
import "./dashboard.css";
import "./profile.css";

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not available";
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
}

function Choice({ label, options, value, onChange }) {
  return (
    <div className="profile-choice" role="group" aria-label={label}>
      <span>{label}</span>
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={o.value === value} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

function DisplaySettings({ onReplayTour }) {
  const [theme, setThemeState] = useState(getTheme);
  const [size, setSizeState] = useState(getTextSize);
  return (
    <section className="profile-card" aria-labelledby="profile-display-title">
      <h2 id="profile-display-title">Display</h2>
      <Choice
        label="Colours"
        options={THEMES}
        value={theme}
        onChange={(v) => {
          setTheme(v);
          setThemeState(v);
        }}
      />
      <Choice
        label="Text size"
        options={TEXT_SIZES}
        value={size}
        onChange={(v) => {
          setTextSize(v);
          setSizeState(v);
        }}
      />
      <button type="button" className="link-btn" onClick={onReplayTour}>
        Show the introduction again
      </button>
    </section>
  );
}

function PasswordForm() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setDone(false);
    try {
      await changePassword(current, next);
      setCurrent("");
      setNext("");
      setDone(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="profile-card" aria-labelledby="profile-password-title">
      <h2 id="profile-password-title">Change password</h2>
      <form onSubmit={handleSubmit}>
        <div className="field">
          <label className="field-label" htmlFor="current-password">
            Current password
          </label>
          <input
            id="current-password"
            className="input"
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
          />
        </div>
        <div className="field">
          <label className="field-label" htmlFor="new-password">
            New password
          </label>
          <input
            id="new-password"
            className="input"
            type="password"
            autoComplete="new-password"
            aria-describedby="new-password-hint"
            value={next}
            onChange={(e) => setNext(e.target.value)}
          />
          <span id="new-password-hint" className="profile-hint">
            At least 8 characters, with a capital letter, a number and a symbol.
          </span>
        </div>
        {error && <p role="alert" className="alert-error">{error}</p>}
        {done && <p role="status" className="profile-done">Your password was changed.</p>}
        <button type="submit" className="btn-ghost" disabled={busy || !current || !next}>
          {busy ? "Saving..." : "Change password"}
        </button>
      </form>
    </section>
  );
}

function ResearchDownload() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleDownload() {
    setBusy(true);
    setError("");
    try {
      await downloadResearchData();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="profile-card" aria-labelledby="profile-research-title">
      <h2 id="profile-research-title">Research data</h2>
      <p>
        Downloads every attempt, answer, survey response and event as CSV files. It has user IDs but
        no names or emails. Keep it private.
      </p>
      {error && <p role="alert" className="alert-error">{error}</p>}
      <button type="button" className="btn-ghost" onClick={handleDownload} disabled={busy}>
        {busy ? "Preparing..." : "Download all data"}
      </button>
    </section>
  );
}

export default function ProfilePage({ onExit, onSignOut }) {
  const confirm = useConfirm();
  const [account, setAccount] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [password, setPassword] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  const load = useCallback(async () => {
    try {
      const data = await fetchAccount();
      setAccount(data);
      setLoadError("");
    } catch (err) {
      setLoadError(err.message || "Could not load your profile.");
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- mount-time fetch; state is only set after the await
    load();
  }, [load]);

  async function handleDelete(event) {
    event.preventDefault();
    setDeleteError("");
    const confirmed = await confirm({
      title: "Delete your account?",
      message:
        "Your account, answers, scores, study path and survey response will be deleted for good. This cannot be undone.",
      confirmLabel: "Delete everything",
      danger: true,
    });
    if (!confirmed) return;

    setDeleting(true);
    try {
      await deleteAccount(password);
      onSignOut();
    } catch (err) {
      setDeleteError(err.message || "Could not delete your account. Try again.");
      setDeleting(false);
    }
  }

  return (
    <main className="dash">
      <header className="dash-header">
        <h1 className="dash-greeting">Your profile</h1>
        <button type="button" className="btn-ghost" onClick={onExit}>
          Back to dashboard
        </button>
      </header>

      <section className="profile-card" aria-labelledby="profile-details-title">
        <h2 id="profile-details-title">Account details</h2>
        {loadError ? (
          <>
            <p role="alert" className="alert-error">{loadError}</p>
            <button type="button" className="btn-ghost" onClick={load}>
              Try again
            </button>
          </>
        ) : !account ? (
          <p>Loading...</p>
        ) : (
          <dl className="profile-details">
            <dt>Name</dt>
            <dd>{account.full_name || "Not given"}</dd>
            <dt>Email</dt>
            <dd>{account.email}</dd>
            <dt>Joined</dt>
            <dd>{formatDate(account.created_at)}</dd>
          </dl>
        )}
      </section>

      <DisplaySettings
        onReplayTour={() => {
          writeSetting(TOUR_KEY, "0");
          onExit();
        }}
      />
      <PasswordForm />
      {account?.is_researcher && <ResearchDownload />}

      <section className="profile-card profile-card--danger" aria-labelledby="profile-delete-title">
        <h2 id="profile-delete-title">Delete my account and data</h2>
        <p>
          This removes your account, answers, scores and survey response for good. Enter your
          password to continue.
        </p>
        <form onSubmit={handleDelete}>
          <div className="field">
            <label className="field-label" htmlFor="delete-password">
              Password
            </label>
            <input
              id="delete-password"
              className="input"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          {deleteError && (
            <p role="alert" className="alert-error">
              {deleteError}
            </p>
          )}
          <button type="submit" className="btn-delete" disabled={!password || deleting}>
            {deleting ? "Deleting..." : "Delete my account"}
          </button>
        </form>
      </section>
    </main>
  );
}
