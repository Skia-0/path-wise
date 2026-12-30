import { useCallback, useEffect, useState } from "react";
import {
  clearToken,
  getToken,
  SESSION_EXPIRED_EVENT,
  SERVER_WAKING_EVENT,
  SERVER_READY_EVENT,
} from "./api/client";
import LoginPage from "./pages/LoginPage";
import SignupPage from "./pages/SignupPage";
import DashboardPage from "./pages/DashboardPage";
import DiagnosticPage from "./pages/DiagnosticPage";
import PracticePage from "./pages/PracticePage";
import NotesPage from "./pages/NotesPage";
import Paper2Page from "./pages/Paper2Page";
import ProfilePage from "./pages/ProfilePage";
import ProgressPage from "./pages/ProgressPage";
import LibraryPage from "./pages/LibraryPage";
import { ForgotPasswordPage, ResetPasswordPage } from "./pages/PasswordPages";
import { ConfirmProvider } from "./components/ConfirmDialog";

/** Reads the token Supabase puts in the address when someone opens a password reset email. */
function readResetLink() {
  const params = new URLSearchParams(window.location.hash.slice(1));
  if (params.get("type") === "recovery" && params.get("access_token")) {
    return { token: params.get("access_token") };
  }
  return params.has("error_code") ? { token: null } : null;
}

function AppContent() {
  const [resetLink, setResetLink] = useState(readResetLink);
  const [signedIn, setSignedIn] = useState(() => Boolean(getToken()));
  const [authView, setAuthView] = useState("login");
  const [route, setRoute] = useState({ name: "dashboard" });
  const [isServerWaking, setIsServerWaking] = useState(false);

  useEffect(() => {
    function handleExpired() {
      setSignedIn(false);
      setRoute({ name: "dashboard" });
    }

    function handleServerWaking() {
      setIsServerWaking(true);
    }

    function handleServerReady() {
      setIsServerWaking(false);
    }

    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired);
    window.addEventListener(SERVER_WAKING_EVENT, handleServerWaking);
    window.addEventListener(SERVER_READY_EVENT, handleServerReady);

    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired);
      window.removeEventListener(SERVER_WAKING_EVENT, handleServerWaking);
      window.removeEventListener(SERVER_READY_EVENT, handleServerReady);
    };
  }, []);

  useEffect(() => {
    // Take the token out of the address bar and the browser history.
    if (resetLink) window.history.replaceState(null, "", window.location.pathname);
  }, [resetLink]);

  const handleLoginSuccess = useCallback(() => {
    setSignedIn(true);
    setRoute({ name: "dashboard" });
  }, []);

  const handleSignOut = useCallback(() => {
    clearToken();
    setSignedIn(false);
    setAuthView("login");
    setRoute({ name: "dashboard" });
  }, []);

  const handleStartDiagnostic = useCallback((subject) => {
    setRoute({ name: "diagnostic", subject });
  }, []);

  const handleStartPractice = useCallback((subject, mode = "adaptive") => {
    // A new run number gives "Practise again" a fresh page.
    setRoute((prev) => ({ name: "practice", subject, mode, run: (prev.run ?? 0) + 1 }));
  }, []);

  const handleOpenProgress = useCallback(() => setRoute({ name: "progress" }), []);
  const handleOpenLibrary = useCallback(() => setRoute({ name: "library" }), []);

  const handleOpenNotes = useCallback((subject = "Core Mathematics") => {
    setRoute({ name: "notes", subject });
  }, []);

  const handleOpenPaper2 = useCallback((subject = "Core Mathematics") => {
    setRoute({ name: "paper2", subject });
  }, []);

  const handleOpenProfile = useCallback(() => {
    setRoute({ name: "profile" });
  }, []);

  const handleExitToDashboard = useCallback(() => {
    setRoute({ name: "dashboard" });
  }, []);

  return (
    <div className="app-root">
      {/* Server Waking Indicator Banner */}
      {isServerWaking && (
        <div className="server-waking-banner" role="status">
          <span className="waking-spinner">⚡</span>
          <span>Connecting to Path-Wise backend... (Waking up server)</span>
        </div>
      )}

      {resetLink ? (
        <ResetPasswordPage
          token={resetLink.token}
          onDone={(view) => {
            setResetLink(null);
            handleSignOut();
            setAuthView(view);
          }}
        />
      ) : !signedIn ? (
        authView === "forgot" ? (
          <ForgotPasswordPage onBack={() => setAuthView("login")} />
        ) : authView === "signup" ? (
          <SignupPage
            onSignupSuccess={handleLoginSuccess}
            onGoToLogin={() => setAuthView("login")}
          />
        ) : (
          <LoginPage
            onLoginSuccess={handleLoginSuccess}
            onGoToSignup={() => setAuthView("signup")}
            onForgotPassword={() => setAuthView("forgot")}
          />
        )
      ) : route.name === "diagnostic" ? (
        <DiagnosticPage
          key={`diagnostic-${route.subject}`}
          subject={route.subject}
          onExit={handleExitToDashboard}
        />
      ) : route.name === "practice" ? (
        <PracticePage
          key={`practice-${route.subject}-${route.mode}-${route.run}`}
          subject={route.subject}
          mode={route.mode}
          onExit={handleExitToDashboard}
          onRestart={() => handleStartPractice(route.subject, route.mode)}
        />
      ) : route.name === "notes" ? (
        <NotesPage
          key={`notes-${route.subject}`}
          initialSubject={route.subject}
          onExit={handleExitToDashboard}
        />
      ) : route.name === "paper2" ? (
        <Paper2Page
          key={`paper2-${route.subject}`}
          initialSubject={route.subject}
          onExit={handleExitToDashboard}
        />
      ) : route.name === "progress" ? (
        <ProgressPage
          onExit={handleExitToDashboard}
          onOpenNotes={handleOpenNotes}
          onOpenPaper2={handleOpenPaper2}
          onStartPractice={handleStartPractice}
        />
      ) : route.name === "library" ? (
        <LibraryPage onExit={handleExitToDashboard} />
      ) : route.name === "profile" ? (
        <ProfilePage onExit={handleExitToDashboard} onSignOut={handleSignOut} />
      ) : (
        <div>
          <nav className="top-nav-bar">
            <button
              type="button"
              className="btn-ghost"
              onClick={() => handleOpenNotes()}
            >
              📖 Study Notes
            </button>
            <button
              type="button"
              className="btn-ghost"
              onClick={() => handleOpenPaper2()}
            >
              📝 Paper 2 Practice
            </button>
            <button type="button" className="btn-ghost" onClick={handleOpenProgress}>
              📈 Progress
            </button>
            <button type="button" className="btn-ghost" onClick={handleOpenLibrary}>
              🔎 Search &amp; saved
            </button>
            <button
              type="button"
              className="btn-ghost"
              onClick={handleOpenProfile}
            >
              👤 Profile
            </button>
          </nav>
          <DashboardPage
            onSignOut={handleSignOut}
            onStartDiagnostic={handleStartDiagnostic}
            onStartPractice={handleStartPractice}
          />
        </div>
      )}
    </div>
  );
}

export default function App() {
  return (
    <ConfirmProvider>
      <AppContent />
    </ConfirmProvider>
  );
}
