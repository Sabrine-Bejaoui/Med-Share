import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import Icon from "./Icon.jsx";
import { Badge, Empty, ErrorBox, ReasonModal, timeAgo, useAction, useToast } from "./ui.jsx";

/** Liste de demandes avec actions de décision (approuver / refuser) si le lecteur en a le droit. */
export default function RequestList({ items, onChange, emptyText = "Aucune demande.", emptyTitle }) {
  const [rejecting, setRejecting] = useState(null);
  const { busy, error, run } = useAction();
  const toast = useToast();

  if (!items.length) return <Empty icon="inbox" title={emptyTitle}>{emptyText}</Empty>;

  const approve = (req) =>
    run(() => api(`/api/requests/${req.id}/approve/`, { method: "POST", body: {} }))
      .then(() => {
        toast(`Demande approuvée — ${req.resource_name}`);
        onChange();
      })
      .catch(() => {});

  return (
    <>
      <ErrorBox error={error} />
      <div className="list">
        {items.map((r) => (
          <div key={r.id} className="card row-card request-row">
            <span className={`type-icon ${r.resource_type}`}><Icon name={r.resource_type === "medication" ? "pill" : "wheelchair"} size={20} /></span>
            <div className="row-main">
              <div className="row-title">
                <Link to={`/demandes/${r.id}`} className="title-link">{r.resource_name}</Link>
                <Badge status={r.status} />
                {r.requires_prescription && <span className="badge warning"><i className="dot" />Ordonnance {r.prescription_attested ? "attestée" : "requise"}</span>}
              </div>
              <p className="muted small"><Icon name="pin" size={13} /> {r.governorate} · demandé {timeAgo(r.created_at)}</p>
              {r.message && <p className="quote">« {r.message} »</p>}
              {r.decision_reason && <p className="small"><strong>Décision :</strong> {r.decision_reason}</p>}
            </div>
            <div className="row-actions">
              {r.viewer.can_decide && (
                <>
                  <button className="btn small success" disabled={busy} onClick={() => approve(r)}><Icon name="check" size={15} /> Approuver</button>
                  <button className="btn small danger-ghost" disabled={busy} onClick={() => setRejecting(r)}><Icon name="x" size={15} /> Refuser</button>
                </>
              )}
              {(r.viewer.is_donor || r.viewer.is_beneficiary) && (
                <Link to={`/messages/${r.id}`} className="btn small ghost"><Icon name="mail" size={15} /> Conversation</Link>
              )}
              <Link to={`/demandes/${r.id}`} className="btn small ghost">Détails <Icon name="chevronRight" size={15} /></Link>
            </div>
          </div>
        ))}
      </div>
      {rejecting && (
        <ReasonModal
          title={`Refuser la demande — ${rejecting.resource_name}`}
          label="Motif du refus (communiqué au bénéficiaire)"
          confirmLabel="Refuser"
          danger
          success="Demande refusée."
          onClose={() => setRejecting(null)}
          onConfirm={(reason) => api(`/api/requests/${rejecting.id}/reject/`, { method: "POST", body: { reason } }).then(onChange)}
        />
      )}
    </>
  );
}
