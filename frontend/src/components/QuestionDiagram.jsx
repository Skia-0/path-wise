import { useEffect, useRef, useState } from "react";
import "./question-tools.css";

const SUPABASE_URL = import.meta.env.VITE_SUPABASE_URL || "";
const DIAGRAM_BUCKET = "question-diagrams";
const MIN_ZOOM = 1;
const MAX_ZOOM = 4;

function diagramSrc(path) {
  if (!path || !SUPABASE_URL) return null;
  const encoded = path.split("/").map(encodeURIComponent).join("/");
  return `${SUPABASE_URL.replace(/\/$/, "")}/storage/v1/object/public/${DIAGRAM_BUCKET}/${encoded}`;
}

function ZoomView({ src, onClose }) {
  const [zoom, setZoom] = useState(1);
  const closeRef = useRef(null);

  useEffect(() => {
    closeRef.current?.focus();
    function handleKey(event) {
      if (event.key === "Escape") onClose();
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [onClose]);

  const change = (step) => setZoom((z) => Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, z + step)));

  return (
    <div className="qt-zoom" role="dialog" aria-modal="true" aria-label="Question diagram">
      <div className="qt-zoom-bar">
        <button type="button" onClick={() => change(-0.5)} disabled={zoom <= MIN_ZOOM} aria-label="Zoom out">
          −
        </button>
        <span>{Math.round(zoom * 100)}%</span>
        <button type="button" onClick={() => change(0.5)} disabled={zoom >= MAX_ZOOM} aria-label="Zoom in">
          +
        </button>
        <button ref={closeRef} type="button" onClick={onClose}>
          Close
        </button>
      </div>
      <div className="qt-zoom-area">
        <img src={src} alt="Question diagram, enlarged" style={{ width: `${zoom * 100}%` }} />
      </div>
    </div>
  );
}

export default function QuestionDiagram({ path }) {
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState(false);
  if (!path) return null;

  const src = diagramSrc(path);
  if (!src || failed) {
    return (
      <div className="qt-diagram-missing">
        The diagram did not load. Check your connection, or report this question.
      </div>
    );
  }
  return (
    <>
      <button type="button" className="qt-diagram-btn" onClick={() => setOpen(true)}>
        <img
          src={src}
          loading="lazy"
          decoding="async"
          alt="Question diagram"
          onError={() => setFailed(true)}
        />
        <span>Tap to enlarge</span>
      </button>
      {open && <ZoomView src={src} onClose={() => setOpen(false)} />}
    </>
  );
}
