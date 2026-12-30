import { useEffect, useRef, useState } from "react";
import "./walkthrough.css";

const STEPS = [
  {
    title: "Start with a diagnostic",
    text: "Answer 15 questions so Path-Wise can see which topics you know and which need work. If you don't know an answer, choose “I don't know”.",
  },
  {
    title: "Practise what you find hard",
    text: "Practice gives you more questions from your weakest topics. Every session updates your mastery bars.",
  },
  {
    title: "Prepare for the real paper",
    text: "Take a timed mock, retry the questions you got wrong, and work through Paper 2 with step-by-step solutions.",
  },
  {
    title: "Watch yourself improve",
    text: "Progress shows your mastery over time and a study plan for the week. Change the text size or colours in Profile.",
  },
];

export default function Walkthrough({ onDone }) {
  const [step, setStep] = useState(0);
  const nextRef = useRef(null);
  const isLast = step === STEPS.length - 1;

  useEffect(() => {
    nextRef.current?.focus();
  }, [step]);

  return (
    <div className="tour-overlay">
      <div className="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-title">
        <p className="tour-count">
          {step + 1} of {STEPS.length}
        </p>
        <h2 id="tour-title">{STEPS[step].title}</h2>
        <p>{STEPS[step].text}</p>
        <div className="tour-actions">
          <button type="button" className="btn-ghost" onClick={onDone}>
            Skip
          </button>
          <button
            ref={nextRef}
            type="button"
            className="btn-primary"
            onClick={() => (isLast ? onDone() : setStep((s) => s + 1))}
          >
            {isLast ? "Get started" : "Next"}
          </button>
        </div>
      </div>
    </div>
  );
}
