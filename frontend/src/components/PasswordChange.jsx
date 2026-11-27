import { useState } from "react";
import { api, setSession } from "../api/client.js";
import Icon from "./Icon.jsx";
import PasswordField from "./PasswordField.jsx";
import { ErrorBox, formatDate, useAction, useToast } from "./ui.jsx";

const RULES = [
  ["8 caractères minimum", (p) => p.length >= 8],
  ["Pas uniquement des chiffres", (p) => p.length > 0 && !/^\d+$/.test(p)],
  ["Lettres et chiffres (recommandé)", (p) => /[a-zA-Z]/.test(p) && /\d/.test(p)],
];

/** « Changer mon mot de passe » : disponible pour tous les rôles. */
export default function PasswordChange({ user }) {
  const toast = useToast();
  const { busy, error, run, setError } = useAction();
  const [f, setF] = useState({ current_password: "", new_password: "", new_password_confirm: "" });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const mismatch = f.new_password_confirm && f.new_password !== f.new_password_confirm;
  const same = f.new_password && f.new_password === f.current_password;

  const submit = (e) => {
    e.preventDefault();
    if (mismatch) return setError(new Error("Les deux nouveaux mots de passe ne correspondent pas."));
    run(async () => {
      const data = await api("/api/auth/me/password/", { method: "POST", body: f });
      // La session courante reçoit de nouveaux jetons ; les autres appareils sont déconnectés.
      setSession({ access: data.access, refresh: data.refresh, user: data.user });
      setF({ current_password: "", new_password: "", new_password_confirm: "" });
      toast(data.message);
    }).catch(() => {});
  };

  return (
    <div className="card" id="securite">
      <h2><Icon name="lock" /> Changer mon mot de passe</h2>
      <p className="muted small">
        {user.password_changed_at ? `Dernière modification le ${formatDate(user.password_changed_at, true)}. ` : ""}
        Après le changement, vos autres sessions (autres appareils) seront déconnectées.
      </p>
      <form className="form" onSubmit={submit} autoComplete="off">
        <PasswordField label="Mot de passe actuel *" value={f.current_password} onChange={set("current_password")} required autoComplete="current-password" />
        <PasswordField label="Nouveau mot de passe *" value={f.new_password} onChange={set("new_password")} required minLength={8} autoComplete="new-password" showStrength />
        <ul className="pw-rules">
          {RULES.map(([label, test]) => (
            <li key={label} className={test(f.new_password) ? "ok" : ""}><Icon name={test(f.new_password) ? "checkCircle" : "info"} size={14} /> {label}</li>
          ))}
          {same && <li className="bad"><Icon name="alert" size={14} /> Doit être différent de l'actuel</li>}
        </ul>
        <PasswordField label="Confirmer le nouveau mot de passe *" value={f.new_password_confirm} onChange={set("new_password_confirm")} required autoComplete="new-password" />
        {mismatch && <p className="field-error"><Icon name="alert" size={14} /> Les mots de passe ne correspondent pas.</p>}
        <ErrorBox error={error} />
        <button className="btn primary" disabled={busy || mismatch || same || f.new_password.length < 8}>
          {busy ? <span className="spinner small" /> : <><Icon name="lock" /> Mettre à jour le mot de passe</>}
        </button>
      </form>
    </div>
  );
}
