import { useCallback, useEffect, useState } from "react";
import { deleteAccount, fetchAccount } from "../api/account";
import { useConfirm } from "../components/confirm-context";
import "./auth.css";
import "./dashboard.css";
import "./profile.css";

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not available";
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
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
