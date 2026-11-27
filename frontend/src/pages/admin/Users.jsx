import { useState } from "react";
import { api, qs } from "../../api/client.js";
import Icon from "../../components/Icon.jsx";
import { Badge, Empty, ErrorBox, Notice, ROLE_LABELS, ReasonModal, SkeletonList, formatDate, initials, useAction, useFetch, useToast } from "../../components/ui.jsx";

const PRESETS = [
  ["Pharmaciens à vérifier", { role: "PHARMACIST", status: "PENDING_VERIFICATION" }],
  ["Tous les comptes", {}],
  ["Suspendus", { status: "SUSPENDED" }],
];

export default function Users() {
  const [filters, setFilters] = useState(PRESETS[0][1]);
  const { data, error, loading, reload } = useFetch(`/api/auth/users/${qs(filters)}`);
  const action = useAction();
  const toast = useToast();
  const [suspending, setSuspending] = useState(null);
  const [q, setQ] = useState("");

  const setStatus = (id, status, reason) =>
    api(`/api/auth/users/${id}/status/`, { method: "PATCH", body: { status, reason } }).then(reload);

  const activate = (u) =>
    action.run(() => setStatus(u.id, "ACTIVE"))
      .then(() => toast(`${u.first_name} ${u.last_name} est maintenant actif.`)).catch(() => {});

  const rows = (data?.results || []).filter((u) =>
    !q || `${u.first_name} ${u.last_name} ${u.email} ${u.license_number || ""}`.toLowerCase().includes(q.toLowerCase()));

  return (
    <div className="container">
      <div className="page-head">
        <div><p className="eyebrow">Administration</p><h1>Utilisateurs</h1></div>
      </div>
      <Notice tone="info" icon="shield">
        Avant d'activer un pharmacien, vérifiez son numéro au tableau de l'Ordre (CNOPT). Un changement de statut prend effet
        au plus tard 30 minutes après (renouvellement de session).
      </Notice>
      <div className="toolbar">
        <div className="chips">
          {PRESETS.map(([label, p]) => (
            <button key={label} className={`chip ${JSON.stringify(p) === JSON.stringify(filters) ? "active" : ""}`} onClick={() => setFilters(p)}>{label}</button>
          ))}
          <select className="chip-select" value={filters.role || ""} onChange={(e) => setFilters({ ...filters, role: e.target.value })}>
            <option value="">Tous les rôles</option>
            {Object.entries(ROLE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </div>
        <div className="input-icon small-input"><Icon name="search" /><input placeholder="Nom, e-mail, n° Ordre…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      </div>
      <ErrorBox error={action.error} />
      {loading ? <SkeletonList /> : error ? <ErrorBox error={error} /> : !rows.length ? <Empty icon="users" title="Aucun compte">Aucun compte ne correspond à ces filtres.</Empty> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Utilisateur</th><th>Rôle</th><th>Gouvernorat</th><th>N° Ordre</th><th>Inscrit le</th><th>Statut</th><th /></tr></thead>
            <tbody>
              {rows.map((u) => (
                <tr key={`${u.id}-${u.role}`}>
                  <td>
                    <div className="user-cell">
                      <span className="avatar">{initials(u)}</span>
                      <div><strong>{u.first_name} {u.last_name}</strong><span className="muted small">{u.email}</span></div>
                    </div>
                  </td>
                  <td>{ROLE_LABELS[u.role]}</td>
                  <td>{u.governorate || "—"}</td>
                  <td className="mono">{u.license_number || "—"}</td>
                  <td>{formatDate(u.created_at)}</td>
                  <td><Badge status={u.status} /></td>
                  <td className="nowrap right">
                    {u.role !== "ADMIN" && u.status !== "ACTIVE" && (
                      <button className="btn small success" disabled={action.busy} onClick={() => activate(u)}>
                        <Icon name="check" size={15} /> {u.status === "PENDING_VERIFICATION" ? "Vérifier et activer" : "Réactiver"}
                      </button>
                    )}
                    {u.role !== "ADMIN" && u.status === "ACTIVE" && (
                      <button className="btn small danger-ghost" onClick={() => setSuspending(u)}>Suspendre</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {suspending && (
        <ReasonModal title={`Suspendre ${suspending.first_name} ${suspending.last_name}`} label="Motif de la suspension"
          confirmLabel="Suspendre" danger success="Compte suspendu." onClose={() => setSuspending(null)}
          onConfirm={(reason) => setStatus(suspending.id, "SUSPENDED", reason)} />
      )}
    </div>
  );
}
