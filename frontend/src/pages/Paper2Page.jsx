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
  if (!src || failed) return <div className="p2-diagram-missing">Diagram unavailable</div>;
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

function QuestionCard({ q, index, mark, onMark }) {
  const [solution, setSolution] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [reported, setReported] = useState(false);

  async function reveal() {
    setLoading(true);
    setError("");
    try {
      setSolution(await fetchPaper2Solution(q.id));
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

  const label = `Question ${q.question_number ?? index + 1}${q.sub_question ? `(${q.sub_question})` : ""}`;

  return (
    <article className="p2-card">
      <header className="p2-card-head">
        <div>
          <div className="p2-card-title">{label}</div>
          <div className="p2-card-meta">
            {q.year ? `WASSCE ${q.year}` : ""}
            {q.topic_name ? ` · ${q.topic_name}` : ""}
          </div>
        </div>
        {q.marks != null && <span className="p2-marks">{q.marks} marks</span>}
      </header>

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
    </article>
  );
}

export default function Paper2Page({ initialSubject = "Core Mathematics", onExit }) {
  const [subject, setSubject] = useState(initialSubject);
  const [meta, setMeta] = useState(null);
  const [mode, setMode] = useState("topic");
  const [topicId, setTopicId] = useState("");
  const [year, setYear] = useState("");
  const [questions, setQuestions] = useState(null);
  const [marks, setMarks] = useState({});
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

  function handleSubjectChange(next) {
    setLoadingMeta(true);
    setError("");
    setMeta(null);
    setTopicId("");
    setYear("");
    setSubject(next);
  }

  const startSet = useCallback(async () => {
    setLoadingSet(true);
    setError("");
    try {
      const list = await fetchPaper2Questions({
        subject,
        topicId: mode === "topic" ? topicId : undefined,
        year: mode === "year" ? Number(year) : undefined,
        limit: 5,
      });
      setMarks({});
      setQuestions(list);
      if (list.length === 0) setError("No questions found for that choice.");
    } catch (err) {
      setError(describeError(err));
    } finally {
      setLoadingSet(false);
    }
  }, [subject, mode, topicId, year]);

  async function handleMark(questionId, gotIt) {
    setMarks((prev) => ({ ...prev, [questionId]: gotIt }));
    try {
      await recordPaper2SelfMark(questionId, gotIt);
    } catch {
      // Self-marking is best-effort and never blocks the student.
    }
  }

  const answered = Object.keys(marks).length;
  const gotCount = Object.values(marks).filter(Boolean).length;
  const inSet = questions && questions.length > 0;

  return (
    <div className="p2-page">
      <header className="p2-header">
        <button type="button" className="btn-ghost" onClick={onExit}>
          ← Dashboard
        </button>
        <h1>Paper 2 Practice</h1>
      </header>

      {!inSet && (
        <section className="p2-setup">
          <p className="p2-intro">
            Choose a set of past WASSCE theory questions. Answer them on paper, then reveal a worked solution for each
            one and compare it with your own working.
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
                Topic (5 random questions)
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
                    {t.name} ({t.count})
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
            {loadingSet ? "Loading questions…" : "Start practice"}
          </button>
        </section>
      )}

      {inSet && (
        <section className="p2-set">
          <div className="p2-set-bar">
            <span>
              {questions.length} question{questions.length === 1 ? "" : "s"} · self-marked {answered}, got {gotCount}
            </span>
            <button type="button" className="btn-ghost" onClick={() => setQuestions(null)}>
              New set
            </button>
          </div>
          {questions.map((q, i) => (
            <QuestionCard key={q.id} q={q} index={i} mark={marks[q.id]} onMark={handleMark} />
          ))}
        </section>
      )}
    </div>
  );
}
