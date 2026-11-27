import { useState } from "react";
import Icon from "./Icon.jsx";

function strength(pw) {
  let score = 0;
  if (pw.length >= 8) score++;
  if (pw.length >= 12) score++;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score++;
  if (/\d/.test(pw)) score++;
  if (/[^A-Za-z0-9]/.test(pw)) score++;
  return Math.min(score, 4);
}
const LABELS = ["Trop court", "Faible", "Moyen", "Bon", "Excellent"];

export default function PasswordField({ label, value, onChange, showStrength, autoComplete = "current-password", ...rest }) {
  const [visible, setVisible] = useState(false);
  const s = strength(value);
  return (
    <label className="field">
      <span>{label}</span>
      <div className="input-icon right">
        <input type={visible ? "text" : "password"} value={value} onChange={onChange} autoComplete={autoComplete} {...rest} />
        <button type="button" className="icon-btn" onClick={() => setVisible(!visible)} aria-label={visible ? "Masquer" : "Afficher"}>
          <Icon name={visible ? "eyeOff" : "eye"} size={18} />
        </button>
      </div>
      {showStrength && value && (
        <span className={`strength s${s}`}>
          <span className="bars">{[0, 1, 2, 3].map((i) => <i key={i} className={i < s ? "on" : ""} />)}</span>
          {LABELS[s]}
        </span>
      )}
    </label>
  );
}
