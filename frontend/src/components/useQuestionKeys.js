import { useEffect, useEffectEvent } from "react";

const LABELS = ["A", "B", "C", "D", "E"];

/** A to E (or 1 to 5) choose an answer. Left and right arrows move between questions. */
export function useQuestionKeys({ enabled, onChoose, onPrevious, onNext }) {
  const handleKey = useEffectEvent((event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.target.closest?.("input, textarea, select")) return;
    if (document.querySelector('[role="alertdialog"], [role="dialog"]')) return;
    const key = event.key.toUpperCase();
    const label = LABELS.includes(key) ? key : LABELS[Number(key) - 1];
    if (label) onChoose(label);
    else if (event.key === "ArrowLeft") onPrevious();
    else if (event.key === "ArrowRight") onNext();
  });

  useEffect(() => {
    if (!enabled) return undefined;
    const listener = (event) => handleKey(event);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, [enabled]);
}
