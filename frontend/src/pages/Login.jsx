import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext.jsx";
import AuthShell from "../components/AuthShell.jsx";
import Icon from "../components/Icon.jsx";
import PasswordField from "../components/PasswordField.jsx";
import { ErrorBox, Notice, useAction, useToast } from "../components/ui.jsx";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const [email, setEmail] = useState(location.state?.email || "");
  const [password, setPassword] = useState("");
  const { busy, error, run } = useAction();

  const submit = (e) => {
    e.preventDefault();
    run(async () => {
      const user = await login(email, password);
      toast(`Bienvenue ${user.first_name} !`);
      navigate(location.state?.from || "/", { replace: true });
    }).catch(() => {});
  };

  return (
    <AuthShell title="Bon retour parmi nous" subtitle="Connectez-vous pour donner, demander ou vérifier.">
      {location.state?.registered && <Notice tone="success" title="Compte créé">{location.state.registered}</Notice>}
      <form className="form" onSubmit={submit}>
        <label className="field">
          <span>E-mail</span>
          <div className="input-icon"><Icon name="mail" /><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" placeholder="vous@exemple.tn" /></div>
        </label>
        <PasswordField label="Mot de passe" value={password} onChange={(e) => setPassword(e.target.value)} required />
        <ErrorBox error={error} />
        <button className="btn primary block large" disabled={busy}>{busy ? <span className="spinner small" /> : <>Se connecter <Icon name="arrowRight" /></>}</button>
      </form>
      <p className="muted center">Pas encore de compte ? <Link to="/inscription">Créer un compte</Link></p>
    </AuthShell>
  );
}
