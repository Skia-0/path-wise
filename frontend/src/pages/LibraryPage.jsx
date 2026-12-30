import { useCallback, useEffect, useState } from "react";
import { fetchBookmarks, searchQuestions } from "../api/learn";
import MathText from "../components/MathText";
import QuestionDiagram from "../components/QuestionDiagram";
import QuestionTools from "../components/QuestionTools";
import "./auth.css";
import "./dashboard.css";
import "./progress.css";
import "./library.css";

const SUBJECTS = ["Core Mathematics", "Elective Physics"];

function QuestionCard({ q, saved, onSavedChange }) {
  const [shown, setShown] = useState(false);
  return (
    <article className="pg-card lib-card">
      <p className="pg-muted">
        {q.subject} · WASSCE {q.year}, question {q.question_number} · {q.topic_name}
      </p>
      <p className="lib-text">
        <MathText>{q.question_text}</MathText>
      </p>
      <QuestionDiagram path={q.diagram_url} />
      <ul className="lib-options">
        {q.options.map((o) => (
          <li key={o.label} className={shown && o.label === q.correct_option ? "lib-correct" : ""}>
            <strong>{o.label}.</strong>{" "}
            <span>
              <MathText>{o.text}</MathText>
              {shown && o.label === q.correct_option && " (correct)"}
            </span>
          </li>
        ))}
      </ul>
      {shown && q.explanation && (
        <p className="lib-explain">
          <MathText>{q.explanation}</MathText>
        </p>
      )}
      <button type="button" className="btn-ghost" onClick={() => setShown((v) => !v)}>
        {shown ? "Hide answer" : "Show answer"}
      </button>
      <QuestionTools questionId={q.id} saved={saved} onSavedChange={onSavedChange} />
    </article>
  );
}

export default function LibraryPage({ onExit }) {
  const [tab, setTab] = useState("search");
  const [subject, setSubject] = useState(SUBJECTS[0]);
  const [text, setText] = useState("");
  const [results, setResults] = useState(null); // null until the first search
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [saved, setSaved] = useState(null); // null while loading
  const [savedError, setSavedError] = useState("");
  const [savedIds, setSavedIds] = useState(() => new Set());

  const loadSaved = useCallback(async () => {
    try {
      const list = await fetchBookmarks();
      setSaved(list);
      setSavedIds(new Set(list.map((q) => q.id)));
      setSavedError("");
    } catch (err) {
      setSavedError(err.message);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- mount-time fetch; state is only set after the await
    loadSaved();
  }, [loadSaved]);

  function changeSaved(questionId, isSaved) {
    setSavedIds((prev) => {
      const next = new Set(prev);
      if (isSaved) next.add(questionId);
      else next.delete(questionId);
      return next;
    });
  }

  function openSaved() {
    setTab("saved");
    loadSaved();
  }

  async function handleSearch(event) {
    event.preventDefault();
    setSearching(true);
    setSearchError("");
    try {
      setResults(await searchQuestions(subject, text.trim()));
    } catch (err) {
      setSearchError(err.message);
    } finally {
      setSearching(false);
    }
  }

  const cards = (list) =>
    list.map((q) => <QuestionCard key={q.id} q={q} saved={savedIds.has(q.id)} onSavedChange={changeSaved} />);

  return (
    <main className="dash">
      <header className="dash-header">
        <h1 className="dash-greeting">Search &amp; saved</h1>
        <button type="button" className="btn-ghost" onClick={onExit}>
          Back to dashboard
        </button>
      </header>

      <div className="pg-tabs" role="group" aria-label="View">
        <button type="button" aria-pressed={tab === "search"} onClick={() => setTab("search")}>
          Search
        </button>
        <button type="button" aria-pressed={tab === "saved"} onClick={openSaved}>
          Saved ({savedIds.size})
        </button>
      </div>

      {tab === "search" && (
        <>
          <form className="lib-form" onSubmit={handleSearch}>
            <select
              className="input"
              aria-label="Subject"
              value={subject}
              onChange={(e) => {
                setSubject(e.target.value);
                setResults(null);
              }}
            >
              {SUBJECTS.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
            <input
              className="input"
              type="search"
              aria-label="Search Paper 1 questions"
              placeholder="Search Paper 1 questions, e.g. probability"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            <button type="submit" className="btn-primary" disabled={searching || text.trim().length < 2}>
              {searching ? "Searching..." : "Search"}
            </button>
          </form>
          {searchError && <p role="alert" className="alert-error">{searchError}</p>}
          {results && results.length === 0 && (
            <p className="dash-empty">No questions match that. Try one word, such as “triangle”.</p>
          )}
          {results && results.length > 0 && (
            <>
              <p className="pg-muted lib-count">
                {results.length === 20 ? "Showing the first 20 matches" : `${results.length} found`}
              </p>
              {cards(results)}
            </>
          )}
        </>
      )}

      {tab === "saved" && (
        <>
          {savedError && <p role="alert" className="alert-error">{savedError}</p>}
          {!saved && !savedError && <p className="dash-empty">Loading your saved questions...</p>}
          {saved && saved.length === 0 && (
            <p className="dash-empty">No saved questions yet. Choose “Save question” during practice to keep one here.</p>
          )}
          {saved && cards(saved)}
        </>
      )}
    </main>
  );
}
