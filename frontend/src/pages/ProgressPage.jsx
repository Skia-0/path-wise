import { useCallback, useEffect, useState } from "react";
import { fetchProgress } from "../api/learn";
import "./dashboard.css";
import "./progress.css";

const SUBJECTS = ["Core Mathematics", "Elective Physics"];
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const MODE_LABEL = { adaptive: "Practice", mock: "Mock exam", retry: "Retry" };

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

/** Mastery at the end of each study day, from the 20% every topic starts at. */
function MasteryLine({ topic }) {
  const values = [20, ...topic.history.map((h) => h.mastery)];
  const width = 160;
  const height = 44;
  const pad = 5;
  const x = (i) => pad + (i * (width - 2 * pad)) / (values.length - 1);
  const y = (v) => height - pad - (v / 100) * (height - 2 * pad);
  const points = values.map((v, i) => `${x(i)},${y(v)}`).join(" ");
  const last = values.length - 1;
  return (
    <svg
      className="pg-line"
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={`${topic.topic_name}: ${topic.history
        .map((h) => `${formatDate(h.date)} ${Math.round(h.mastery)}%`)
        .join(", ")}`}
    >
      <line x1={pad} x2={width - pad} y1={y(60)} y2={y(60)} className="pg-line-goal" />
      <polyline points={points} className="pg-line-path" />
      <circle cx={x(last)} cy={y(values[last])} r="3.5" className="pg-line-dot" />
    </svg>
  );
}

/** A fixed weekly routine, filled in with the student's two weakest topics. */
function buildPlan(topics) {
  const first = topics[0]?.topic_name;
  const second = topics[1]?.topic_name ?? first;
  return [
    { text: `Read the notes on ${first}`, action: "notes" },
    { text: "Do one practice session", action: "practice" },
    { text: `Answer Paper 2 questions on ${first}`, action: "paper2" },
    { text: `Read the notes on ${second}`, action: "notes" },
    { text: "Retry the questions you got wrong", action: "retry" },
    { text: "Take a timed mock", action: "mock" },
    { text: `Answer Paper 2 questions on ${second}`, action: "paper2" },
  ];
}

const ACTION_LABEL = {
  notes: "Open notes",
  practice: "Practise",
  paper2: "Open Paper 2",
  retry: "Retry",
  mock: "Start mock",
};

export default function ProgressPage({ onExit, onOpenNotes, onOpenPaper2, onStartPractice }) {
  const [subject, setSubject] = useState(SUBJECTS[0]);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const result = await fetchProgress(subject);
      setData(result);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, [subject]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- mount-time fetch; state is only set after the await
    load();
  }, [load]);

  function changeSubject(next) {
    if (next === subject) return;
    setData(null);
    setError("");
    setSubject(next);
  }

  function runAction(action) {
    if (action === "notes") onOpenNotes(subject);
    else if (action === "paper2") onOpenPaper2(subject);
    else onStartPractice(subject, action === "practice" ? "adaptive" : action);
  }

  const today = (new Date().getDay() + 6) % 7; // Monday is 0
  const started = data && data.questions_answered > 0;
  const ready = data && data.subject === subject;

  return (
    <main className="dash">
      <header className="dash-header">
        <h1 className="dash-greeting">Your progress</h1>
        <button type="button" className="btn-ghost" onClick={onExit}>
          Back to dashboard
        </button>
      </header>

      <div className="pg-tabs" role="group" aria-label="Subject">
        {SUBJECTS.map((s) => (
          <button key={s} type="button" aria-pressed={s === subject} onClick={() => changeSubject(s)}>
            {s}
          </button>
        ))}
      </div>

      {error && (
        <div className="dash-error">
          <p>{error}</p>
          <button type="button" className="btn-primary" onClick={load}>
            Try again
          </button>
        </div>
      )}
      {!error && !ready && <p className="dash-empty">Loading your progress...</p>}

      {ready && !started && (
        <section className="pg-card">
          <h2>Nothing to show yet</h2>
          <p className="pg-muted">
            Finish your {subject} diagnostic from the dashboard. Your mastery and a weekly plan will appear here.
          </p>
        </section>
      )}

      {ready && started && (
        <>
          <dl className="pg-stats">
            <div>
              <dt>Study streak</dt>
              <dd>
                {data.streak_days} {data.streak_days === 1 ? "day" : "days"}
              </dd>
            </div>
            <div>
              <dt>Questions marked</dt>
              <dd>{data.questions_answered}</dd>
            </div>
          </dl>

          <section className="pg-card">
            <h2>Mastery by topic</h2>
            <p className="pg-muted">Weakest first. The dashed line is 60%, the level to aim for.</p>
            <ul className="pg-topics">
              {data.topics.map((t) => (
                <li key={t.topic_code}>
                  <span className="pg-topic-name">{t.topic_name}</span>
                  {t.history.length > 0 ? (
                    <>
                      <MasteryLine topic={t} />
                      <span className="pg-topic-value">{Math.round(t.mastery)}%</span>
                    </>
                  ) : (
                    <span className="pg-muted pg-topic-none">Not tried yet</span>
                  )}
                </li>
              ))}
            </ul>
          </section>

          <section className="pg-card">
            <h2>This week&apos;s plan</h2>
            <p className="pg-muted">Built around your two weakest topics. It changes as you improve.</p>
            <ol className="pg-plan">
              {buildPlan(data.topics).map((item, i) => (
                <li key={DAYS[i]} className={i === today ? "pg-today" : ""}>
                  <span className="pg-day">{i === today ? "Today" : DAYS[i]}</span>
                  <span className="pg-task">{item.text}</span>
                  {i === today && (
                    <button type="button" className="btn-ghost" onClick={() => runAction(item.action)}>
                      {ACTION_LABEL[item.action]}
                    </button>
                  )}
                </li>
              ))}
            </ol>
          </section>

          {data.recent_sessions.length > 0 && (
            <section className="pg-card">
              <h2>Recent sessions</h2>
              <ul className="pg-sessions">
                {data.recent_sessions.map((s) => (
                  <li key={s.completed_at}>
                    <span>{MODE_LABEL[s.mode] ?? "Practice"}</span>
                    <span className="pg-muted">{formatDate(s.completed_at)}</span>
                    <strong>{Math.round(s.score ?? 0)}%</strong>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </main>
  );
}
