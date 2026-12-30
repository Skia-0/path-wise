/*
 * Shows simple maths typed as plain text in a readable form:
 *   10^-6 -> superscript, log_3 -> subscript, sqrt(3) -> √(3), 10*sqrt(3) -> 10×√(3)
 * Anything it does not recognise is left exactly as it was.
 */
const TOKEN = /\^\(([^()]{1,20})\)|\^\{([^{}]{1,20})\}|\^([-+]?[0-9]+|[-+]?[a-zA-Z])|(?<=[A-Za-z0-9)])_(?:\{([^{}]{1,20})\}|([0-9]+|[a-z]+))/g;

function tidy(text) {
  return text.replace(/\bsqrt(?=\()/g, "√").replace(/(?<=[\w)])\s*\*\s*(?=[\w(√])/g, "×");
}

export default function MathText({ children }) {
  const text = tidy(String(children ?? ""));
  const parts = [];
  let last = 0;
  for (const match of text.matchAll(TOKEN)) {
    if (match.index > last) parts.push(text.slice(last, match.index));
    const sup = match[1] ?? match[2] ?? match[3];
    const value = (sup ?? match[4] ?? match[5]).replace(/-/g, "−");
    parts.push(
      sup !== undefined ? <sup key={match.index}>{value}</sup> : <sub key={match.index}>{value}</sub>
    );
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return <>{parts}</>;
}
