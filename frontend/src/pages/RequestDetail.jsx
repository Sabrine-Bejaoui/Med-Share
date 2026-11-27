import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import Icon from "../components/Icon.jsx";
import Timeline from "../components/Timeline.jsx";
import { Badge, ErrorBox, Loader, Notice, ReasonModal, Stepper, formatDate, initials, useAction, useFetch, useToast } from "../components/ui.jsx";

const STEPS = ["Demande envoyée", "Décision", "Remise"];
const POSITION = { EN_ATTENTE: 1, APPROUVEE: 2, REFUSEE: 1, ANNULEE: 1, REMISE_CONFIRMEE: 3 };

export default function RequestDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { has } = useAuth();
  const { data: r, error, loading, reload } = useFetch(`/api/requests/${id}/`);
  const action = useAction();
  const [modal, setModal] = useState(null);

  if (loading) return <Loader />;
  if (error) return <div className="container narrow"><ErrorBox error={error} /></div>;

  const post = (verb, body = {}) => api(`/api/requests/${id}/${verb}/`, { method: "POST", body }).then(reload);
  const act = (verb, message) => action.run(() => post(verb)).then(() => toast(message)).catch(() => {});
  const isMed = r.resource_type === "medication";
  const resourceLink = isMed ? `/medicaments/${r.resource_id}` : `/equipements/${r.resource_id}`;
  const other = r.contacts?.other_party;
  const v = r.viewer;

  return (
    <div className="container narrow wide-form">
      <button className="back-btn" onClick={() => navigate(-1)}><Icon name="arrowLeft" size={16} /> Retour</button>
      <div className="card">
        <div className="request-head">
          <span className={`type-icon big ${r.resource_type}`}><Icon name={isMed ? "pill" : "wheelchair"} size={26} /></span>
          <div>
            <p className="eyebrow">{isMed ? "Demande de médicament" : "Demande d'équipement"}</p>
            <h1>{r.resource_name}</h1>
            <Badge status={r.status} />
          </div>
        </div>
        <Stepper steps={STEPS} current={POSITION[r.status] ?? 0} failed={["REFUSEE", "ANNULEE"].includes(r.status)} />

        <div className="facts-grid">
          <div><Icon name="pin" /><span>Gouvernorat</span><strong>{r.governorate}</strong></div>
          <div><Icon name="calendar" /><span>Envoyée le</span><strong>{formatDate(r.created_at, true)}</strong></div>
          <div><Icon name="user" /><span>Décision par</span><strong>Le donateur</strong></div>
          {r.requires_prescription && <div><Icon name="file" /><span>Ordonnance</span><strong>{r.prescription_attested ? "Attestée" : "Requise"}</strong></div>}
        </div>
        {r.message && <p className="quote">« {r.message} »</p>}
        {r.decision_reason && <Notice tone={r.status === "REFUSEE" ? "danger" : "success"} title="Décision">{r.decision_reason} — {formatDate(r.decided_at, true)}</Notice>}
        {r.cancel_reason && <Notice tone="info" title="Annulation">{r.cancel_reason}</Notice>}
        {r.status === "EN_ATTENTE" && v.is_donor && <Notice tone="info">Répondez au bénéficiaire dans la conversation, puis acceptez ou refusez sa demande.</Notice>}
        {r.status === "EN_ATTENTE" && v.is_beneficiary && <Notice tone="info">Le donateur va examiner votre demande. Échangez avec lui dans la conversation.</Notice>}
        <div className="actions start">
          <Link to={resourceLink} className="btn ghost small"><Icon name="eye" size={15} /> Voir l'article</Link>
          {(v.is_donor || v.is_beneficiary) && <Link to={`/messages/${r.id}`} className="btn primary small"><Icon name="mail" size={15} /> Ouvrir la conversation</Link>}
        </div>

        {other && (
          <div className="contact-card">
            <div className="contact-person">
              <span className="avatar big">{initials(other)}</span>
              <div>
                <p className="eyebrow">{v.is_donor ? "Bénéficiaire" : "Donateur"}</p>
                <strong>{other.first_name} {other.last_name}</strong>
                <span className="muted small"><Icon name="pin" size={13} /> {other.governorate}</span>
              </div>
            </div>
            <div className="contact-actions">
              <a className="btn ghost" href={`mailto:${other.email}`}><Icon name="mail" /> {other.email}</a>
              {other.phone && <a className="btn ghost" href={`tel:${other.phone}`}><Icon name="phone" /> {other.phone}</a>}
            </div>
            <p className="small muted"><Icon name="shield" size={14} /> {r.contacts.notice}</p>
          </div>
        )}

        <ErrorBox error={action.error} />
        <div className="actions start">
          {v.can_decide && (
            <>
              <button className="btn success" disabled={action.busy} onClick={() => act("approve", "Demande approuvée.")}><Icon name="check" /> Approuver</button>
              <button className="btn danger-ghost" onClick={() => setModal("reject")}><Icon name="x" /> Refuser</button>
            </>
          )}
          {v.can_complete && (
            <button className="btn primary" disabled={action.busy} onClick={() => act("complete", "Remise confirmée. Merci pour ce geste solidaire !")}>
              <Icon name="handshake" /> {v.is_donor ? "Confirmer la remise" : "Confirmer la réception"}
            </button>
          )}
          {v.can_cancel && <button className="btn danger-ghost" onClick={() => setModal("cancel")}><Icon name="x" /> Annuler ma demande</button>}
        </div>
      </div>

      {has("PHARMACIST", "ADMIN") && (
        <section className="section card">
          <h2>Historique de la demande</h2>
          <Timeline resourceId={r.id} />
        </section>
      )}

      {modal === "reject" && (
        <ReasonModal title="Refuser la demande" label="Motif du refus" confirmLabel="Refuser" danger success="Demande refusée."
          onClose={() => setModal(null)} onConfirm={(reason) => post("reject", { reason })} />
      )}
      {modal === "cancel" && (
        <ReasonModal title="Annuler ma demande" label="Raison (facultatif)" required={false} confirmLabel="Annuler la demande" danger
          success="Demande annulée." onClose={() => setModal(null)} onConfirm={(reason) => post("cancel", { reason })} />
      )}
    </div>
  );
}
