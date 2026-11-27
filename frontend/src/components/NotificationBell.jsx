import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import Icon from "./Icon.jsx";
import { timeAgo } from "./ui.jsx";

export const TYPE_ICONS = {
  "medication.submitted": "shield", "medication.validated": "checkCircle", "medication.rejected": "alert",
  "medication.expired": "calendar", "equipment.removed": "alert", "request.created": "inbox",
  "request.approved": "checkCircle", "request.rejected": "x", "request.cancelled": "x",
  "request.completed": "handshake", "message.sent": "mail", "user.pharmacist_activated": "shield",
  "user.password_changed": "shield",
};
export const TYPE_TONES = {
  "medication.validated": "success", "request.approved": "success", "request.completed": "success",
  "medication.rejected": "danger", "request.rejected": "danger", "equipment.removed": "danger",
  "user.password_changed": "warning", "medication.expired": "warning",
};

/** Interroge périodiquement un compteur (notifications ou messages non lus). */
export function useCounter(path, ms) {
  const [count, setCount] = useState(0);
  const location = useLocation();
  const refresh = useCallback(() => api(path).then((d) => setCount(d.unread || 0)).catch(() => {}), [path]);
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, ms);
    return () => clearInterval(t);
  }, [refresh, ms, location.pathname]);
  return [count, refresh];
}

export function MessagesLink() {
  const [count] = useCounter("/api/requests/conversations/unread/", 15000);
  return (
    <Link to="/messages" className="header-icon" aria-label={`Messages${count ? ` (${count} non lus)` : ""}`} title="Messages">
      <Icon name="mail" size={20} />
      {count > 0 && <span className="count">{count > 99 ? "99+" : count}</span>}
    </Link>
  );
}

export default function NotificationBell() {
  const [count, refresh] = useCounter("/api/notifications/unread/", 20000);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState(null);
  const ref = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    const close = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const toggle = () => {
    setOpen(!open);
    if (!open) api("/api/notifications/?limit=8").then((d) => setItems(d.results)).catch(() => setItems([]));
  };
  const openItem = (n) => {
    setOpen(false);
    if (!n.read) api(`/api/notifications/${n.id}/read/`, { method: "POST", body: {} }).then(refresh).catch(() => {});
    if (n.link) navigate(n.link);
  };
  const readAll = () => api("/api/notifications/read-all/", { method: "POST", body: {} })
    .then(() => { refresh(); setItems((all) => all?.map((n) => ({ ...n, read: true }))); }).catch(() => {});

  return (
    <div className="user-menu" ref={ref}>
      <button className={`header-icon ${count ? "ring" : ""}`} onClick={toggle} aria-label={`Notifications${count ? ` (${count} non lues)` : ""}`} aria-expanded={open}>
        <Icon name="bell" size={20} />
        {count > 0 && <span className="count">{count > 99 ? "99+" : count}</span>}
      </button>
      {open && (
        <div className="dropdown notif-dropdown">
          <div className="notif-head">
            <strong>Notifications</strong>
            {count > 0 && <button className="link-btn small" onClick={readAll}>Tout marquer comme lu</button>}
          </div>
          {items === null ? <p className="muted center small">Chargement…</p> : !items.length ? (
            <p className="muted center small notif-empty"><Icon name="bell" /> Aucune notification pour le moment.</p>
          ) : items.map((n) => (
            <button key={n.id} className={`notif-item ${n.read ? "" : "unread"}`} onClick={() => openItem(n)}>
              <span className={`notif-icon ${TYPE_TONES[n.type] || "info"}`}><Icon name={TYPE_ICONS[n.type] || "info"} size={16} /></span>
              <span className="notif-text">
                <strong>{n.title}</strong>
                <span>{n.body}</span>
                <em>{timeAgo(n.created_at)}</em>
              </span>
            </button>
          ))}
          <Link to="/notifications" className="notif-all" onClick={() => setOpen(false)}>Voir toutes les notifications <Icon name="chevronRight" size={14} /></Link>
        </div>
      )}
    </div>
  );
}
