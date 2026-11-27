import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import Icon from "../components/Icon.jsx";
import { TYPE_ICONS, TYPE_TONES } from "../components/NotificationBell.jsx";
import { Empty, ErrorBox, SkeletonList, formatDate, timeAgo, useFetch, useToast } from "../components/ui.jsx";

export default function Notifications() {
  const { data, error, loading, reload } = useFetch("/api/notifications/?limit=100");
  const [filter, setFilter] = useState("all");
  const navigate = useNavigate();
  const toast = useToast();

  const open = (n) => {
    if (!n.read) api(`/api/notifications/${n.id}/read/`, { method: "POST", body: {} }).then(reload).catch(() => {});
    if (n.link) navigate(n.link);
  };
  const readAll = () => api("/api/notifications/read-all/", { method: "POST", body: {} })
    .then(() => { toast("Toutes les notifications sont marquées comme lues."); reload(); }).catch(() => {});

  const items = (data?.results || []).filter((n) => filter === "all" || !n.read);
  return (
    <div className="container narrow wide-form">
      <div className="page-head">
        <div><p className="eyebrow">Centre de notifications</p><h1>Notifications {data?.unread > 0 && <span className="count big">{data.unread}</span>}</h1></div>
        {data?.unread > 0 && <button className="btn ghost small" onClick={readAll}><Icon name="check" size={15} /> Tout marquer comme lu</button>}
      </div>
      <div className="tabs underline">
        <button className={filter === "all" ? "active" : ""} onClick={() => setFilter("all")}>Toutes</button>
        <button className={filter === "unread" ? "active" : ""} onClick={() => setFilter("unread")}>Non lues</button>
      </div>
      {loading ? <SkeletonList /> : error ? <ErrorBox error={error} /> : !items.length ? (
        <Empty icon="bell" title="Rien de neuf">Vous serez prévenu ici des validations, demandes et nouveaux messages.</Empty>
      ) : (
        <div className="list">
          {items.map((n) => (
            <button key={n.id} className={`card notif-row ${n.read ? "" : "unread"}`} onClick={() => open(n)}>
              <span className={`notif-icon big ${TYPE_TONES[n.type] || "info"}`}><Icon name={TYPE_ICONS[n.type] || "info"} size={20} /></span>
              <span className="notif-text">
                <strong>{n.title}</strong>
                <span>{n.body}</span>
                <em title={formatDate(n.created_at, true)}>{timeAgo(n.created_at)}</em>
              </span>
              {!n.read && <span className="unread-dot" aria-label="Non lue" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
