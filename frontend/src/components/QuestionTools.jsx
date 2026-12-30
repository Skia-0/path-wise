import { useState } from "react";
import { reportQuestion, setBookmark } from "../api/learn";
import "./question-tools.css";

const REASONS = [
  { value: "wrong_answer", label: "The answer is wrong" },
  { value: "unclear", label: "The question is unclear" },
  { value: "diagram", label: "The diagram is wrong or missing" },
  { value: "other", label: "Something else" },
];

/** Save and report buttons for one Paper 1 question. */
export default function QuestionTools({ questionId, saved, onSavedChange }) {
  const [reporting, setReporting] = useState(false);
  const [reason, setReason] = useState(REASONS[0].value);
  const [note, setNote] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function toggleSaved() {
    setMessage("");
    onSavedChange(questionId, !saved); // show the change at once, undo it if the server refuses
    try {
      await setBookmark(questionId, !saved);
    } catch (err) {
      onSavedChange(questionId, saved);
      setMessage(err.message);
    }
  }

  async function sendReport() {
    setBusy(true);
    setMessage("");
    try {
      await reportQuestion({ questionId, reason, note });
      setReporting(false);
      setNote("");
      setMessage("Thank you. Your report was sent.");
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="qt-tools">
      <div className="qt-tools-row">
        <button type="button" className="qt-link" onClick={toggleSaved} aria-pressed={saved}>
          {saved ? "★ Saved" : "☆ Save question"}
        </button>
        <button
          type="button"
          className="qt-link"
          onClick={() => setReporting((v) => !v)}
          aria-expanded={reporting}
        >
          ⚑ Report a problem
        </button>
      </div>
      {reporting && (
        <div className="qt-report">
          <label>
            What is wrong?
            <select value={reason} onChange={(e) => setReason(e.target.value)}>
              {REASONS.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Details (optional)
            <textarea rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
          <button type="button" className="btn-ghost" onClick={sendReport} disabled={busy}>
            {busy ? "Sending..." : "Send report"}
          </button>
        </div>
      )}
      {message && <p className="qt-message" role="status">{message}</p>}
    </div>
  );
}
