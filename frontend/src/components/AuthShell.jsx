import logo from "../assets/logo.jpg";
import Icon from "./Icon.jsx";

/** Mise en page des écrans connexion / inscription : panneau de marque + formulaire. */
export default function AuthShell({ title, subtitle, children }) {
  return (
    <div className="auth-shell container">
      <aside className="auth-aside">
        <img src={logo} alt="MedShare" className="auth-logo" />
        <h2>Chaque don compte.</h2>
        <p>Rejoignez une communauté qui fait circuler les ressources médicales en toute sécurité.</p>
        <ul>
          <li><Icon name="shield" /> Médicaments vérifiés par des pharmaciens</li>
          <li><Icon name="eye" /> Vos coordonnées protégées jusqu'à l'accord</li>
          <li><Icon name="heart" /> Des dons gratuits, partout en Tunisie</li>
        </ul>
      </aside>
      <div className="auth-card card">
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
        {children}
      </div>
    </div>
  );
}
