import Icon from "./Icon.jsx";
import { Loader, ROLE_LABELS, formatDate, useFetch } from "./ui.jsx";

const ICONS = { submitted: "upload", validated: "shield", rejected: "x", withdrawn: "trash", removed: "trash", reserved: "clock",
  released: "refresh", handed_over: "handshake", expired: "calendar", published: "upload", created: "inbox", approved: "checkCircle",
  cancelled: "x", completed: "handshake", registered: "user", pharmacist_activated: "shield", status_changed: "user" };
const TONES = { rejected: "danger", removed: "danger", cancelled: "danger", validated: "success", approved: "success", completed: "success", handed_over: "success" };

/** Historique d'une ressource (pharmacien / administrateur). */
export default function Timeline({ resourceId }) {
  const { data, loading, error } = useFetch(`/api/history/resource/${resourceId}/`);
  if (loading) return <Loader />;
  if (error) return null;
  if (!data.results.length) return <p className="muted">Aucun événement enregistré.</p>;
  return <EventList items={data.results} />;
}

export function EventList({ items, showResource }) {
  return (
    <ul className="timeline">
      {items.map((e) => {
        const verb = e.type.split(".")[1];
        return (
          <li key={e.event_id} className={TONES[verb] || ""}>
            <span className="tl-icon"><Icon name={ICONS[verb] || "info"} size={15} /></span>
            <div className="tl-body">
              <strong>{e.label}</strong>
              <span className="muted small">
                {formatDate(e.occurred_at, true)} · {e.actor_roles?.length ? e.actor_roles.map((r) => ROLE_LABELS[r] || r).join(", ") : "automatique"}
                {showResource && <span className="mono"> · {e.resource_type} {e.resource_id?.slice(0, 8)}</span>}
              </span>
              {e.data?.reason && <span className="small">Motif : {e.data.reason}</span>}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
