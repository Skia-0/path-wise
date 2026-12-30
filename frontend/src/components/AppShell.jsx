import { useEffect, useRef, useState } from "react";
import { readSetting, writeSetting } from "../settings";
import Brand from "./Brand";
import "./app-shell.css";

const MENU_KEY = "pathwise_menu";

const ICONS = {
  dashboard: <path d="M4 11.5 12 5l8 6.5V20h-5.5v-5h-5v5H4z" />,
  notes: <path d="M12 6.5C10 5 7 4.5 4 5v13.5c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5V5c-3-.5-6 0-8 1.5zm0 0V20" />,
  paper2: <path d="M6 3.5h8.5L19 8v12.5H6zM14 3.5V8.5h5M9 12.5h7M9 16.5h5" />,
  progress: <path d="M4 4v16h16M7.5 15.5l4-4.5 3 2.5L19.5 7" />,
  library: <path d="M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5 20.5 20.5" />,
  profile: <path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20.5c.8-4 3.7-6 7.5-6s6.7 2 7.5 6" />,
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  collapse: <path d="M14.5 7 9.5 12l5 5" />,
  expand: <path d="M9.5 7l5 5-5 5" />,
};

const ITEMS = [
  { name: "dashboard", label: "Dashboard" },
  { name: "notes", label: "Study notes" },
  { name: "paper2", label: "Paper 2 practice" },
  { name: "progress", label: "Progress" },
  { name: "library", label: "Search & saved" },
  { name: "profile", label: "Profile" },
];

function Icon({ name }) {
  return (
    <svg className="shell-icon" viewBox="0 0 24 24" aria-hidden="true">
      {ICONS[name]}
    </svg>
  );
}

/**
 * Side menu for every page except a running diagnostic or practice session.
 * On a computer it narrows to icons. On a phone it opens over the page from the top bar.
 */
export default function AppShell({ current, onNavigate, children }) {
  const [narrow, setNarrow] = useState(() => readSetting(MENU_KEY, "wide") === "narrow");
  const [open, setOpen] = useState(false); // phones only
  const menuButtonRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    function handleKey(event) {
      if (event.key !== "Escape") return;
      setOpen(false);
      menuButtonRef.current?.focus();
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [open]);

  function toggleNarrow() {
    writeSetting(MENU_KEY, narrow ? "wide" : "narrow");
    setNarrow(!narrow);
  }

  function go(name) {
    setOpen(false);
    onNavigate(name);
  }

  return (
    <div className={`shell${narrow ? " shell--narrow" : ""}${open ? " shell--open" : ""}`}>
      <header className="shell-top">
        <button
          ref={menuButtonRef}
          type="button"
          className="shell-square"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          aria-controls="shell-menu"
          onClick={() => setOpen((v) => !v)}
        >
          <Icon name="menu" />
        </button>
        <Brand />
      </header>

      {open && <div className="shell-shade" onClick={() => setOpen(false)} />}

      <aside id="shell-menu" className="shell-side">
        <div className="shell-head">
          <span className="shell-brand">
            <Brand />
          </span>
          <button
            type="button"
            className="shell-square"
            aria-label={narrow ? "Expand menu" : "Shrink menu to icons"}
            title={narrow ? "Expand menu" : "Shrink menu to icons"}
            aria-expanded={!narrow}
            onClick={toggleNarrow}
          >
            <Icon name={narrow ? "expand" : "collapse"} />
          </button>
        </div>
        <nav aria-label="Main">
          {ITEMS.map((item) => (
            <button
              key={item.name}
              type="button"
              className="shell-item"
              aria-current={item.name === current ? "page" : undefined}
              aria-label={item.label}
              title={narrow ? item.label : undefined}
              onClick={() => go(item.name)}
            >
              <Icon name={item.name} />
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
      </aside>

      <div className="shell-main">{children}</div>
    </div>
  );
}
