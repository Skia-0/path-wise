import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";
import {
  fetchPaper2Meta,
  fetchPaper2Questions,
  fetchPaper2Solution,
  recordPaper2SelfMark,
  reportPaper2Solution,
} from "../api/paper2";
import "./paper2.css";

const ALL_SUBJECTS = ["Core Mathematics", "Elective Physics"];
const SUPABASE_URL = import.meta.env.VITE_SUPABASE_URL || "";
const DIAGRAM_BUCKET = "question-diagrams";

function diagramSrc(path) {
  if (!path || !SUPABASE_URL) return null;
  const encoded = path.split("/").map(encodeURIComponent).join("/");
  return `${SUPABASE_URL.replace(/\/$/, "")}/storage/v1/object/public/${DIAGRAM_BUCKET}/${encoded}`;
}

function describeError(err) {
  if (err instanceof ApiError && err.message) return err.message;
  return "Something went wrong. Please try again.";
}

function Diagram({ path }) {
  const [failed, setFailed] = useState(false);
  if (!path) return null;
  const src = diagramSrc(path);
  if (!src || failed) {
    const file = path.split("/").pop();
    return (
      <div className="p2-diagram-missing" title={path}>
        Diagram unavailable
        <div className="p2-diagram-file">{file}</div>
      </div>
    );
  }
  return (
    <a href={src} target="_blank" rel="noreferrer" className="p2-diagram-link" title="Open the diagram at full size">
      <img className="p2-diagram" src={src} alt="Question diagram. Click to open at full size." onError={() => setFailed(true)} />
    </a>
  );
}

function SolutionView({ solution, onReport, reported }) {
  return (
    <div className="p2-solution">
      <div className="p2-solution-head">
        <span className="p2-badge">{solution.is_ai_generated ? "AI worked solution" : "Reference answer"}</span>
        <span className="p2-solution-note">Compare with your own working. Verify with your teacher if unsure.</span>
      </div>

      {!solution.agrees_with_reference && (
        <div className="p2-warning" role="alert">
          This worked solution gives a different answer from the stored reference answer. Check both carefully
          before trusting either.
        </div>
      )}

      <div className="p2-final">
        <span className="p2-final-label">Final answer</span>
        <span className="p2-final-value">{solution.final_answer}</span>
      </div>

      <ol className="p2-steps">
        {solution.steps.map((s, i) => (
          <li key={i} className="p2-step">
            <div className="p2-step-title">{s.title}</div>
            <pre className="p2-step-working">{s.working}</pre>
          </li>
        ))}
      </ol>

      {solution.key_formulae.length > 0 && (
        <div className="p2-block">
          <div className="p2-block-title">Key formulae</div>
          <ul>
            {solution.key_formulae.map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </ul>
        </div>
      )}

      {solution.common_mistake && (
        <div className="p2-block">
          <div className="p2-block-title">Common mistake</div>
          <p>{solution.common_mistake}</p>
        </div>
      )}

      {solution.is_ai_generated && solution.reference_answer && (
        <details className="p2-reference">
          <summary>Show the stored reference answer</summary>
          <p>{solution.reference_answer}</p>
        </details>
      )}

      <button type="button" className="btn-ghost p2-report" onClick={onReport} disabled={reported}>
        {reported ? "Reported. Thank you." : "Report a wrong solution"}
      </button>
    </div>
  );
}

function PartCard({ q, solution, onSolution, mark, onMark }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [reported, setReported] = useState(false);

  async function reveal() {
    setLoading(true);
    setError("");
    try {
      onSolution(q.id, await fetchPaper2Solution(q.id));
    } catch (err) {
      setError(describeError(err));
    } finally {
      setLoading(false);
    }
  }

  async function report() {
    setReported(true);
    try {
      await reportPaper2Solution(q.id);
    } catch {
      // Reporting is best-effort.
    }
  }

  return (
    <div className="p2-part">
      <div className="p2-part-head">
        {q.sub_question ? <span className="p2-part-label">({q.sub_question})</span> : <span />}
        {q.marks != null && <span className="p2-marks">{q.marks} marks</span>}
      </div>

      <p className="p2-question">{q.question_text}</p>
      <Diagram path={q.diagram_url} />

      {!solution && (
        <div className="p2-actions">
          <p className="p2-hint">Write your answer on paper first, then reveal the solution to compare.</p>
          <button type="button" className="btn-primary" onClick={reveal} disabled={loading}>
            {loading ? "Preparing solution…" : "Show solution"}
          </button>
        </div>
      )}
      {error && <div className="p2-error" role="alert">{error}</div>}

      {solution && (
        <>
          <SolutionView solution={solution} onReport={report} reported={reported} />
          <div className="p2-selfmark">
            <span>How did your answer compare?</span>
            <button
              type="button"
              className={`p2-mark-btn${mark === true ? " p2-mark-btn--yes" : ""}`}
              onClick={() => onMark(q.id, true)}
            >
              I got it
            </button>
            <button
              type="button"
              className={`p2-mark-btn${mark === false ? " p2-mark-btn--no" : ""}`}
              onClick={() => onMark(q.id, false)}
            >
              I missed it
            </button>
          </div>
        </>
      )}
    </div>
  );
}

function QuestionCard({ number, parts, solutions, marks, onSolution, onMark }) {
  const first = parts[0];
  return (
    <article className="p2-card">
      <header className="p2-card-head">
        <div className="p2-card-title">Question {number}</div>
        <div className="p2-card-meta">
          {first.year ? `WASSCE ${first.year}` : ""}
          {first.topic_name ? ` · ${first.topic_name}` : ""}
        </div>
      </header>
      {parts.map((q) => (
        <PartCard
          key={q.id}
          q={q}
          solution={solutions[q.id]}
          onSolution={onSolution}
          mark={marks[q.id]}
          onMark={onMark}
        />
      ))}
    </article>
  );
}

function groupParts(questions) {
  const groups = [];
  const index = new Map();
  for (const q of questions) {
    const key = `${q.year}-${q.question_number}`;
    if (!index.has(key)) {
      index.set(key, groups.length);
      groups.push([]);
    }
    groups[index.get(key)].push(q);
  }
  return groups;
}

const SETS_KEY = "pathwise_paper2_sets_v1";
const MAX_SAVED_SETS = 10;

function loadSets() {
  try {
    const raw = JSON.parse(localStorage.getItem(SETS_KEY) || "[]");
    return Array.isArray(raw) ? raw : [];
  } catch {
    return [];
  }
}

function saveSets(sets) {
  try {
    localStorage.setItem(SETS_KEY, JSON.stringify(sets.slice(0, MAX_SAVED_SETS)));
  } catch {
    // Storage can be full or blocked. The page still works without it.
  }
}

function formatWhen(iso) {
  try {
    return new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

export default function Paper2Page({ initialSubject = "Core Mathematics", onExit }) {
  const [subject, setSubject] = useState(initialSubject);
  const [meta, setMeta] = useState(null);
  const [mode, setMode] = useState("topic");
  const [topicId, setTopicId] = useState("");
  const [year, setYear] = useState("");
  const [savedSets, setSavedSets] = useState(loadSets);
  const [activeId, setActiveId] = useState(null);
  const [loadingMeta, setLoadingMeta] = useState(true);
  const [loadingSet, setLoadingSet] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetchPaper2Meta(subject)
      .then((m) => {
        if (cancelled) return;
        setMeta(m);
        if (m.topics.length > 0) setTopicId(m.topics[0].id);
        if (m.years.length > 0) setYear(String(m.years[0]));
      })
      .catch((err) => !cancelled && setError(describeError(err)))
      .finally(() => !cancelled && setLoadingMeta(false));
    return () => {
      cancelled = true;
    };
  }, [subject]);

  const active = savedSets.find((x) => x.id === activeId) || null;

  // Every change to a set is written straight to LocalStorage, so the student can leave and come back.
  const updateSets = useCallback((updater) => {
    setSavedSets((prev) => {
      const next = updater(prev);
      saveSets(next);
      return next;
    });
  }, []);

  function updateActive(patch) {
    updateSets((prev) => prev.map((x) => (x.id === activeId ? { ...x, ...patch(x) } : x)));
  }

  function handleSubjectChange(next) {
    setLoadingMeta(true);
    setError("");
    setMeta(null);
    setTopicId("");
    setYear("");
    setSubject(next);
  }

  async function startSet() {
    setLoadingSet(true);
    setError("");
    try {
      const list = await fetchPaper2Questions({
        subject,
        topicId: mode === "topic" ? topicId : undefined,
        year: mode === "year" ? Number(year) : undefined,
        limit: 3,
      });
      if (list.length === 0) {
        setError("No questions found for that choice.");
        return;
      }
      const topicName = meta?.topics.find((t) => t.id === topicId)?.name;
      const label = mode === "topic" ? topicName || "Topic practice" : `WASSCE ${year} full paper`;
      const id = `${Date.now()}`;
      const entry = { id, subject, label, createdAt: new Date().toISOString(), questions: list, solutions: {}, marks: {} };
      updateSets((prev) => [entry, ...prev]);
      setActiveId(id);
    } catch (err) {
      setError(describeError(err));
    } finally {
      setLoadingSet(false);
    }
  }

  function handleSolution(questionId, solution) {
    updateActive((x) => ({ solutions: { ...x.solutions, [questionId]: solution } }));
  }

  async function handleMark(questionId, gotIt) {
    updateActive((x) => ({ marks: { ...x.marks, [questionId]: gotIt } }));
    try {
      await recordPaper2SelfMark(questionId, gotIt);
    } catch {
      // Self-marking is best-effort and never blocks the student.
    }
  }

  function deleteSet(id) {
    updateSets((prev) => prev.filter((x) => x.id !== id));
    if (id === activeId) setActiveId(null);
  }

  const groups = active ? groupParts(active.questions) : [];
  const marked = active ? Object.keys(active.marks).length : 0;
  const gotCount = active ? Object.values(active.marks).filter(Boolean).length : 0;

  return (
    <div className="p2-page">
      <header className="p2-header">
        <button type="button" className="btn-ghost" onClick={onExit}>
          ← Dashboard
        </button>
        <h1>Paper 2 Practice</h1>
      </header>

      {!active && (
        <>
          <section className="p2-setup">
            <p className="p2-intro">
              Choose a set of past WASSCE theory questions. Answer them on paper, then reveal a worked solution for each
              part and compare it with your own working. Your sets are saved on this device, so you can leave and come
              back to any of them.
            </p>

            <div className="p2-field">
              <label htmlFor="p2-subject">Subject</label>
              <select id="p2-subject" className="p2-select" value={subject} onChange={(e) => handleSubjectChange(e.target.value)}>
                {ALL_SUBJECTS.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>

            <div className="p2-field">
              <label>Practise by</label>
              <div className="p2-toggle">
                <button type="button" className={mode === "topic" ? "p2-toggle-on" : ""} onClick={() => setMode("topic")}>
                  Topic (3 random questions)
                </button>
                <button type="button" className={mode === "year" ? "p2-toggle-on" : ""} onClick={() => setMode("year")}>
                  Full past paper
                </button>
              </div>
            </div>

            {loadingMeta && <p className="p2-hint">Loading…</p>}

            {meta && mode === "topic" && (
              <div className="p2-field">
                <label htmlFor="p2-topic">Topic</label>
                <select id="p2-topic" className="p2-select" value={topicId} onChange={(e) => setTopicId(e.target.value)}>
                  {meta.topics.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name} ({t.count} {t.count === 1 ? "part" : "parts"})
                    </option>
                  ))}
                </select>
              </div>
            )}

            {meta && mode === "year" && (
              <div className="p2-field">
                <label htmlFor="p2-year">Year</label>
                <select id="p2-year" className="p2-select" value={year} onChange={(e) => setYear(e.target.value)}>
                  {meta.years.map((y) => (
                    <option key={y} value={y}>
                      WASSCE {y}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {error && <div className="p2-error" role="alert">{error}</div>}

            <button
              type="button"
              className="btn-primary"
              onClick={startSet}
              disabled={loadingSet || loadingMeta || !meta || (mode === "topic" ? !topicId : !year)}
            >
              {loadingSet ? "Loading questions…" : "Start new set"}
            </button>
          </section>

          {savedSets.length > 0 && (
            <section className="p2-setup">
              <h2 className="p2-recent-title">Your recent sets</h2>
              {savedSets.map((x) => {
                const n = groupParts(x.questions).length;
                const done = Object.keys(x.marks || {}).length;
                return (
                  <div key={x.id} className="p2-recent">
                    <div className="p2-recent-info">
                      <div className="p2-recent-name">
                        {x.subject} · {x.label}
                      </div>
                      <div className="p2-recent-meta">
                        {formatWhen(x.createdAt)} · {n} question{n === 1 ? "" : "s"} · {Object.keys(x.solutions || {}).length} solution
                        {Object.keys(x.solutions || {}).length === 1 ? "" : "s"} viewed · {done} self-marked
                      </div>
                    </div>
                    <div className="p2-recent-actions">
                      <button type="button" className="btn-primary" onClick={() => setActiveId(x.id)}>
                        Open
                      </button>
                      <button type="button" className="btn-ghost" onClick={() => deleteSet(x.id)} aria-label="Delete this set">
                        Delete
                      </button>
                    </div>
                  </div>
                );
              })}
            </section>
          )}
        </>
      )}

      {active && (
        <section className="p2-set">
          <div className="p2-set-bar">
            <span>
              {active.subject} · {active.label} · self-marked {marked}, got {gotCount}
            </span>
            <button type="button" className="btn-ghost" onClick={() => setActiveId(null)}>
              ← All sets
            </button>
          </div>
          {groups.map((parts, i) => (
            <QuestionCard
              key={`${parts[0].year}-${parts[0].question_number}`}
              number={i + 1}
              parts={parts}
              solutions={active.solutions}
              marks={active.marks}
              onSolution={handleSolution}
              onMark={handleMark}
            />
          ))}
        </section>
      )}
    </div>
  );
}
