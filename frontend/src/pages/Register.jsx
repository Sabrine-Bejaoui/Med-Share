import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import AuthShell from "../components/AuthShell.jsx";
import Icon from "../components/Icon.jsx";
import PasswordField from "../components/PasswordField.jsx";
import { ErrorBox, GOVERNORATES, Notice, useAction } from "../components/ui.jsx";

function Choice({ checked, onChange, icon, title, text, type = "checkbox", name }) {
  return (
    <label className={`choice ${checked ? "checked" : ""}`}>
      <input type={type} name={name} checked={checked} onChange={onChange} />
      <span className="choice-icon"><Icon name={icon} size={22} /></span>
      <span><strong>{title}</strong><small>{text}</small></span>
      <span className="choice-check"><Icon name="check" size={14} stroke={3} /></span>
    </label>
  );
}

export default function Register() {
  const navigate = useNavigate();
  const { busy, error, run, setError } = useAction();
  const [kind, setKind] = useState("member");
  const [roles, setRoles] = useState({ DONOR: true, BENEFICIARY: true });
  const [f, setF] = useState({
    first_name: "", last_name: "", email: "", password: "", password2: "",
    phone: "", governorate: "Tunis", license_number: "", consent: false,
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  const submit = (e) => {
    e.preventDefault();
    if (f.password !== f.password2) return setError(new Error("Les deux mots de passe ne correspondent pas."));
    const chosen = kind === "pharmacist" ? ["PHARMACIST"] : Object.keys(roles).filter((r) => roles[r]);
    if (!chosen.length) return setError(new Error("Choisissez au moins : donner ou recevoir."));
    const { password2, ...body } = f;
    run(async () => {
      const data = await api("/api/auth/register/", {
        method: "POST", auth: false, body: { ...body, phone: body.phone.replace(/\s/g, ""), roles: chosen },
      });
      navigate("/connexion", { state: { registered: data.message, email: f.email } });
    }).catch(() => {});
  };

  return (
    <AuthShell title="Créer un compte" subtitle="Quelques informations pour rejoindre MedShare.">
      <form className="form" onSubmit={submit}>
        <div className="choices two">
          <Choice type="radio" name="kind" checked={kind === "member"} onChange={() => setKind("member")} icon="heart" title="Particulier" text="Je donne et/ou je reçois" />
          <Choice type="radio" name="kind" checked={kind === "pharmacist"} onChange={() => setKind("pharmacist")} icon="shield" title="Pharmacien" text="Je vérifie les médicaments" />
        </div>

        {kind === "member" ? (
          <div className="choices two">
            <Choice checked={roles.DONOR} onChange={(e) => setRoles({ ...roles, DONOR: e.target.checked })} icon="gift" title="Donner" text="Médicaments, équipements" />
            <Choice checked={roles.BENEFICIARY} onChange={(e) => setRoles({ ...roles, BENEFICIARY: e.target.checked })} icon="inbox" title="Recevoir" text="Faire des demandes" />
          </div>
        ) : (
          <Notice tone="info">Votre compte sera activé après vérification de votre inscription au tableau de l'Ordre des pharmaciens.</Notice>
        )}

        <div className="row">
          <label className="field"><span>Prénom *</span><input value={f.first_name} onChange={set("first_name")} required maxLength={80} /></label>
          <label className="field"><span>Nom *</span><input value={f.last_name} onChange={set("last_name")} required maxLength={80} /></label>
        </div>
        <label className="field"><span>E-mail *</span>
          <div className="input-icon"><Icon name="mail" /><input type="email" value={f.email} onChange={set("email")} required autoComplete="email" placeholder="vous@exemple.tn" /></div>
        </label>
        <div className="row">
          <label className="field"><span>Téléphone</span>
            <div className="input-icon"><Icon name="phone" /><input value={f.phone} onChange={set("phone")} placeholder="+216 22 123 456" inputMode="tel" /></div>
          </label>
          <label className="field"><span>Gouvernorat *</span>
            <select value={f.governorate} onChange={set("governorate")}>{GOVERNORATES.map((g) => <option key={g}>{g}</option>)}</select>
          </label>
        </div>
        {kind === "pharmacist" && (
          <label className="field"><span>N° d'inscription à l'Ordre des pharmaciens *</span><input value={f.license_number} onChange={set("license_number")} required placeholder="ex. TN-PH-2048" /></label>
        )}
        <div className="row">
          <PasswordField label="Mot de passe *" value={f.password} onChange={set("password")} required minLength={8} autoComplete="new-password" showStrength />
          <PasswordField label="Confirmation *" value={f.password2} onChange={set("password2")} required autoComplete="new-password" />
        </div>
        <label className="check">
          <input type="checkbox" checked={f.consent} onChange={set("consent")} required />
          <span>J'accepte le traitement de mes données pour la mise en relation (loi organique n° 2004-63). Mes coordonnées ne sont
            partagées qu'après l'approbation d'une demande. *</span>
        </label>
        <ErrorBox error={error} />
        <button className="btn primary block large" disabled={busy}>{busy ? <span className="spinner small" /> : <>Créer mon compte <Icon name="arrowRight" /></>}</button>
      </form>
      <p className="muted center">Déjà inscrit ? <Link to="/connexion">Se connecter</Link></p>
    </AuthShell>
  );
}
