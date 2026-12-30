const THEME_KEY = "pathwise_theme";
const SIZE_KEY = "pathwise_text_size";
export const TOUR_KEY = "pathwise_tour_done";

export const THEMES = [
  { value: "dark", label: "Dark" },
  { value: "light", label: "Light" },
];
export const TEXT_SIZES = [
  { value: "1", label: "Normal" },
  { value: "1.15", label: "Large" },
  { value: "1.3", label: "Largest" },
];

/* Storage can be blocked by the browser. Settings then last until the page is closed. */
export function readSetting(key, fallback) {
  try {
    return localStorage.getItem(key) || fallback;
  } catch {
    return fallback;
  }
}

export function writeSetting(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Nothing to do: the choice still applies to this visit.
  }
}

function pick(list, value) {
  return list.some((item) => item.value === value) ? value : list[0].value;
}

export const getTheme = () => pick(THEMES, readSetting(THEME_KEY, "dark"));
export const getTextSize = () => pick(TEXT_SIZES, readSetting(SIZE_KEY, "1"));

export function setTheme(value) {
  writeSetting(THEME_KEY, value);
  document.documentElement.dataset.theme = value;
}

function applyZoom(value) {
  document.documentElement.style.zoom = value;
  document.documentElement.style.setProperty("--zoom", value); // used where a height is a full screen
}

export function setTextSize(value) {
  writeSetting(SIZE_KEY, value);
  applyZoom(value);
}

export function applySettings() {
  document.documentElement.dataset.theme = getTheme();
  applyZoom(getTextSize());
}
