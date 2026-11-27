import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import Icon from "./Icon.jsx";

// ---------------------------------------------------------------- libellés

export const STATUS = {
  SOUMIS: ["En vérification", "info"],
  VALIDE: ["Disponible", "success"],
  REFUSE: ["Refusé", "danger"],
  RESERVE: ["Réservé", "warning"],
  REMIS: ["Remis", "neutral"],
  EXPIRE: ["Périmé", "neutral"],
  RETIRE: ["Retiré", "neutral"],
  DISPONIBLE: ["Disponible", "success"],
  EN_ATTENTE: ["En attente", "info"],
  APPROUVEE: ["Approuvée", "success"],
  REFUSEE: ["Refusée", "danger"],
  ANNULEE: ["Annulée", "neutral"],
  REMISE_CONFIRMEE: ["Remise confirmée", "teal"],
  // vérification pharmaceutique de l'article
  PENDING: ["En attente de vérification", "info"],
  APPROVED: ["Approuvé", "success"],
  REJECTED: ["Refusé", "danger"],
  NOT_REQUIRED: ["Sans vérification", "neutral"],
  // disponibilité de l'article
  UNAVAILABLE: ["Non publié", "neutral"],
  AVAILABLE: ["Disponible", "teal"],
  RESERVED: ["Réservé", "warning"],
  DONATED: ["Donné", "neutral"],
  WITHDRAWN: ["Retiré", "neutral"],
  EXPIRED: ["Périmé", "neutral"],
  ACTIVE: ["Actif", "success"],
  PENDING_VERIFICATION: ["En attente de vérification", "warning"],
  SUSPENDED: ["Suspendu", "danger"],
};

export const ROLE_LABELS = {
  DONOR: "Donateur",
  BENEFICIARY: "Bénéficiaire",
  PHARMACIST: "Pharmacien",
  ADMIN: "Administrateur",
};

export const GOVERNORATES = [
  "Ariana", "Béja", "Ben Arous", "Bizerte", "Gabès", "Gafsa", "Jendouba", "Kairouan", "Kasserine",
  "Kébili", "Le Kef", "Mahdia", "La Manouba", "Médenine", "Monastir", "Nabeul", "Sfax", "Sidi Bouzid",
  "Siliana", "Sousse", "Tataouine", "Tozeur", "Tunis", "Zaghouan",
];

export function formatDate(value, withTime = false) {
  if (!value) return "—";
  const d = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  return d.toLocaleString("fr-FR", withTime
    ? { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "2-digit", month: "short", year: "numeric" });
}

export function timeAgo(value) {
  if (!value) return "";
  const s = Math.round((Date.now() - new Date(value).getTime()) / 1000);
  if (s < 60) return "à l'instant";
  if (s < 3600) return `il y a ${Math.floor(s / 60)} min`;
  if (s < 86400) return `il y a ${Math.floor(s / 3600)} h`;
  const d = Math.floor(s / 86400);
  return d < 30 ? `il y a ${d} j` : formatDate(value);
}

export function initials(user) {
  return `${user?.first_name?.[0] || ""}${user?.last_name?.[0] || ""}`.toUpperCase() || "?";
}

// ---------------------------------------------------------------- notifications (toasts)

const ToastContext = createContext(() => {});

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const push = useCallback((message, tone = "success") => {
    const id = Math.random().toString(36).slice(2);
    setToasts((t) => [...t, { id, message, tone }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500);
  }, []);
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.tone}`}>
            <Icon name={t.tone === "danger" ? "alert" : t.tone === "info" ? "info" : "checkCircle"} />
            <span>{t.message}</span>
            <button className="icon-btn" onClick={() => setToasts((all) => all.filter((x) => x.id !== t.id))} aria-label="Fermer">
              <Icon name="x" size={16} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);

// ---------------------------------------------------------------- composants

export function Badge({ status, children, tone }) {
  const [label, t] = STATUS[status] || [status, "neutral"];
  return <span className={`badge ${tone || t}`}><i className="dot" />{children || label}</span>;
}

export function ErrorBox({ error }) {
  if (!error) return null;
  return (
    <div className="notice danger" role="alert">
      <Icon name="alert" />
      <div style={{ whiteSpace: "pre-line" }}>{error.message || String(error)}</div>
    </div>
  );
}

export function Notice({ tone = "info", icon, title, children }) {
  return (
    <div className={`notice ${tone}`}>
      <Icon name={icon || (tone === "warning" ? "alert" : tone === "success" ? "checkCircle" : "info")} />
      <div>{title && <strong className="notice-title">{title}</strong>}{children}</div>
    </div>
  );
}

export function Loader({ label = "Chargement…" }) {
  return <div className="loader"><span className="spinner" />{label}</div>;
}

export function SkeletonGrid({ count = 8 }) {
  return (
    <div className="grid cards-4">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="card item skeleton-card">
          <div className="skeleton img" />
          <div className="item-body"><div className="skeleton line w70" /><div className="skeleton line w50" /><div className="skeleton line w40" /></div>
        </div>
      ))}
    </div>
  );
}

export function SkeletonList({ count = 3 }) {
  return (
    <div className="list">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="card row-card"><div className="skeleton thumb" /><div className="row-main"><div className="skeleton line w50" /><div className="skeleton line w70" /></div></div>
      ))}
    </div>
  );
}

export function Empty({ icon = "inbox", title, children, action }) {
  return (
    <div className="empty">
      <div className="empty-icon"><Icon name={icon} size={30} /></div>
      {title && <h3>{title}</h3>}
      <p>{children}</p>
      {action}
    </div>
  );
}

export function Photo({ src, alt }) {
  const [loaded, setLoaded] = useState(false);
  if (!src) return <div className="photo placeholder"><Icon name="box" size={32} /></div>;
  return (
    <div className={`photo-wrap ${loaded ? "loaded" : ""}`}>
      <img className="photo" src={src} alt={alt} onLoad={() => setLoaded(true)} />
    </div>
  );
}

export function Modal({ title, onClose, children, wide }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="icon-btn" onClick={onClose} aria-label="Fermer"><Icon name="x" /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

/** Fenêtre de confirmation avec motif (obligatoire ou facultatif). */
export function ReasonModal({ title, label = "Motif", required = true, confirmLabel = "Confirmer", danger, onConfirm, onClose, success }) {
  const [reason, setReason] = useState("");
  const { busy, error, run } = useAction();
  const toast = useToast();
  const submit = (e) => {
    e.preventDefault();
    run(() => onConfirm(reason.trim()))
      .then(() => {
        if (success) toast(success);
        onClose();
      })
      .catch(() => {});
  };
  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={submit} className="form">
        <label className="field">
          <span>{label}{required && " *"}</span>
          <textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} required={required} minLength={required ? 3 : 0} autoFocus />
        </label>
        <ErrorBox error={error} />
        <div className="actions">
          <button type="button" className="btn ghost" onClick={onClose}>Annuler</button>
          <button className={`btn ${danger ? "danger" : "primary"}`} disabled={busy}>{busy ? <span className="spinner small" /> : confirmLabel}</button>
        </div>
      </form>
    </Modal>
  );
}

/** Étapes horizontales (suivi d'une demande, d'un dépôt). */
export function Stepper({ steps, current, failed }) {
  return (
    <ol className="stepper">
      {steps.map((label, i) => {
        const state = i < current ? "done" : i === current ? (failed ? "failed" : "current") : "todo";
        return (
          <li key={label} className={state}>
            <span className="step-dot">{state === "done" ? <Icon name="check" size={14} stroke={3} /> : state === "failed" ? <Icon name="x" size={14} stroke={3} /> : i + 1}</span>
            <span className="step-label">{label}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function StatCard({ icon, label, value, tone = "teal", to, hint }) {
  const content = (
    <>
      <span className={`stat-icon ${tone}`}><Icon name={icon} size={22} /></span>
      <span className="stat-text">
        <span className="stat-value">{value ?? <span className="skeleton line w40" />}</span>
        <span className="stat-label">{label}</span>
        {hint && <span className="stat-hint">{hint}</span>}
      </span>
    </>
  );
  return to ? <Link to={to} className="card stat link-card">{content}</Link> : <div className="card stat">{content}</div>;
}

// ---------------------------------------------------------------- hooks

export function useFetch(path) {
  const [state, setState] = useState({ data: null, error: null, loading: Boolean(path) });
  const latest = useRef(path);
  const load = useCallback(() => {
    latest.current = path;
    if (!path) return;
    setState((s) => ({ ...s, loading: true, error: null }));
    api(path)
      .then((data) => latest.current === path && setState({ data, error: null, loading: false }))
      .catch((error) => latest.current === path && setState({ data: null, error, loading: false }));
  }, [path]);
  useEffect(load, [load]);
  return { ...state, reload: load };
}

/** Exécute une action asynchrone avec indicateur et erreur. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const run = useCallback(async (fn) => {
    setBusy(true);
    setError(null);
    try {
      return await fn();
    } catch (err) {
      setError(err);
      throw err;
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, error, run, setError };
}
