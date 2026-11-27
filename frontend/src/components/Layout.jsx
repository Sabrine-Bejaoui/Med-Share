import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { checkHealth } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import logo from "../assets/logo.jpg";
import Icon from "./Icon.jsx";
import NotificationBell, { MessagesLink } from "./NotificationBell.jsx";
import { ROLE_LABELS, initials, useAction, useToast } from "./ui.jsx";

/** Bandeau affiché si la passerelle / les services ne répondent pas. */
function HealthBanner() {
  const [down, setDown] = useState(false);
  useEffect(() => {
    let timer;
    const probe = async () => {
      const ok = await checkHealth();
      setDown(!ok);
      timer = setTimeout(probe, ok ? 60000 : 5000);
    };
    probe();
    return () => clearTimeout(timer);
  }, []);
  if (!down) return null;
  return (
    <div className="banner danger">
      <Icon name="alert" />
      Les services MedShare ne répondent pas. Vérifiez que l'application est lancée
      (<code>.\scripts\medshare.ps1 start</code>) — nouvelle tentative automatique…
    </div>
  );
}

function PendingBanner() {
  const { user, reload } = useAuth();
  const { busy, run } = useAction();
  const toast = useToast();
  if (!user || user.status === "ACTIVE") return null;
  const check = () =>
    run(async () => {
      const u = await reload();
      toast(u.status === "ACTIVE" ? "Votre compte est maintenant actif !" : "Votre compte n'est pas encore vérifié.", u.status === "ACTIVE" ? "success" : "info");
    }).catch(() => {});
  return (
    <div className="banner warning">
      <Icon name="clock" />
      {user.status === "PENDING_VERIFICATION"
        ? "Votre inscription à l'Ordre est en cours de vérification par un administrateur."
        : "Votre compte est suspendu. Contactez l'administrateur."}
      <button className="btn small light" onClick={check} disabled={busy}><Icon name="refresh" size={14} /> Actualiser</button>
    </div>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    const close = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  const onLogout = async () => {
    await logout();
    navigate("/");
  };
  return (
    <div className="user-menu" ref={ref}>
      <button className="avatar-btn" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="avatar">{initials(user)}</span>
        <span className="avatar-name">{user.first_name}</span>
        <Icon name="chevronDown" size={16} />
      </button>
      {open && (
        <div className="dropdown" onClick={() => setOpen(false)}>
          <div className="dropdown-head">
            <strong>{user.first_name} {user.last_name}</strong>
            <span className="muted small">{user.email}</span>
            <span className="chips">{user.roles.map((r) => <span key={r} className="chip">{ROLE_LABELS[r]}</span>)}</span>
          </div>
          <Link to="/profil"><Icon name="user" /> Mon profil</Link>
          <Link to="/profil#securite"><Icon name="lock" /> Changer mon mot de passe</Link>
          <Link to="/notifications"><Icon name="bell" /> Notifications</Link>
          <button onClick={onLogout}><Icon name="logout" /> Déconnexion</button>
        </div>
      )}
    </div>
  );
}

export default function Layout({ children }) {
  const { user, has } = useAuth();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    setOpen(false);
    // Chaque nouvelle page s'ouvre en haut (React Router conserve sinon la position de la page précédente).
    // « instant » : pas d'animation, même si html a scroll-behavior: smooth.
    if (!location.hash) window.scrollTo({ top: 0, left: 0, behavior: "instant" });
  }, [location.pathname, location.hash]);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    window.addEventListener("scroll", onScroll);
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const links = [];
  if (user) {
    links.push(["/catalogue", "Catalogue", "search"]);
    if (has("DONOR")) links.push(["/donner", "Donner", "gift"], ["/mes-dons", "Mes dons", "box"]);
    if (has("BENEFICIARY")) links.push(["/mes-demandes", "Mes demandes", "inbox"]);
    if (has("DONOR", "BENEFICIARY")) links.push(["/messages", "Messages", "mail"]);
    if (has("PHARMACIST")) links.push(["/pharmacien/verification", "Vérifications", "shield"]);
    if (has("ADMIN")) links.push(["/admin/utilisateurs", "Utilisateurs", "users"], ["/admin/demandes", "Demandes", "clipboard"]);
    if (has("ADMIN", "PHARMACIST")) links.push(["/historique", "Historique", "history"]);
  }

  // Messagerie : la page occupe exactement la hauteur de l'écran ; seules la liste et le fil défilent
  // (évite le double défilement page + messages).
  const fullHeight = location.pathname.startsWith("/messages");

  return (
    <div className={`app ${fullHeight ? "app--fill" : ""}`}>
      <header className={`header ${scrolled ? "scrolled" : ""}`}>
        <div className="container header-inner">
          <Link to="/" className="brand" aria-label="Accueil MedShare">
            <img src={logo} alt="MedShare" />
          </Link>
          <nav className={`nav ${open ? "open" : ""}`}>
            {links.map(([to, label, icon]) => (
              <NavLink key={to} to={to}><Icon name={icon} size={17} />{label}</NavLink>
            ))}
            {!user && (
              <>
                <NavLink to="/connexion">Connexion</NavLink>
                <Link to="/inscription" className="btn primary small">Créer un compte</Link>
              </>
            )}
          </nav>
          <div className="header-right">
            {user && (has("DONOR", "BENEFICIARY")) && <MessagesLink />}
            {user && <NotificationBell />}
            {user && <UserMenu />}
            <button className="icon-btn menu-toggle" onClick={() => setOpen(!open)} aria-label="Menu">
              <Icon name={open ? "x" : "menu"} size={22} />
            </button>
          </div>
        </div>
      </header>
      <HealthBanner />
      <PendingBanner />
      <main className="main" key={location.pathname}>{children}</main>
      {!fullHeight && <footer className="footer">
        <div className="container footer-inner">
          <div>
            <img src={logo} alt="" className="footer-logo" />
            <p className="muted">Donner • Partager • Prendre soin</p>
          </div>
          <div>
            <h4>Engagements</h4>
            <p><Icon name="shield" size={15} /> Chaque médicament vérifié par un pharmacien</p>
            <p><Icon name="heart" size={15} /> Dons 100 % gratuits</p>
            <p><Icon name="eye" size={15} /> Coordonnées partagées seulement après accord</p>
          </div>
          <div>
            <h4>Important</h4>
            <p className="muted small">
              MedShare ne remplace ni un avis médical ni la dispensation en officine. En cas d'urgence, appelez le 190 (SAMU).
            </p>
          </div>
        </div>
      </footer>}
    </div>
  );
}
