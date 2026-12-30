import "./brand.css";

/** The PathWise logo. The name can be hidden where only the mark fits. */
export default function Brand({ nameHidden = false }) {
  return (
    <span className="pw-brand">
      <img src="/logo-mark.svg" alt={nameHidden ? "PathWise" : ""} width="36" height="36" />
      {!nameHidden && (
        <span className="pw-brand-name">
          Path<span>Wise</span>
        </span>
      )}
    </span>
  );
}
