import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import Icon from "../components/Icon.jsx";
import Gallery from "../components/Gallery.jsx";
import PhotoManager from "../components/PhotoManager.jsx";
import RequestForm from "../components/RequestForm.jsx";
import Timeline from "../components/Timeline.jsx";
import { Badge, ErrorBox, Loader, Notice, Stepper, formatDate, useAction, useFetch, useToast } from "../components/ui.jsx";

const FLOW = ["Déposé", "Vérifié", "Réservé", "Remis"];
const STEP = { SOUMIS: 1, VALIDE: 2, REFUSE: 1, RESERVE: 3, REMIS: 4, EXPIRE: 2, RETIRE: 1 };

export default function MedicationDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { has } = useAuth();
  const { data: m, error, loading, reload } = useFetch(`/api/medications/${id}/`);
  const action = useAction();

  if (loading) return <Loader />;
  if (error) return <div className="container narrow"><ErrorBox error={error} /><Link to="/catalogue">← Catalogue</Link></div>;

  const canRequest = has("BENEFICIARY") && m.status === "VALIDE" && !m.is_mine;
  const withdraw = () =>
    action.run(() => api(`/api/medications/${id}/withdraw/`, { method: "POST", body: {} }))
      .then(() => { toast("Don retiré."); reload(); }).catch(() => {});

  return (
    <div className="container">
      <button className="back-btn" onClick={() => navigate(-1)}><Icon name="arrowLeft" size={16} /> Retour</button>
      <div className="detail">
        <div className="detail-media">
          <Gallery urls={m.photo_urls} alt={m.name} />
          {m.is_mine && m.status === "SOUMIS" && <PhotoManager urls={m.photo_urls} base={`/api/medications/${m.id}/photos/`} onUpdated={reload} />}
        </div>
        <div className="detail-info">
          <div className="row-title">
            {(m.is_mine || has("PHARMACIST", "ADMIN")) && <Badge status={m.verification_status} />}
            {m.availability !== "UNAVAILABLE" && <Badge status={m.availability} />}
            {m.requires_prescription && <span className="badge warning"><i className="dot" />Sur ordonnance</span>}
          </div>
          <h1>{m.name} <span className="muted">{m.dosage}</span></h1>
          <p className="lead-sm">{m.dci} · {m.form_label}</p>

          {(m.is_mine || has("PHARMACIST", "ADMIN")) && (
            <Stepper steps={FLOW} current={STEP[m.status] ?? 0} failed={["REFUSE", "RETIRE", "EXPIRE"].includes(m.status)} />
          )}

          <div className="facts-grid">
            <div><Icon name="box" /><span>Quantité</span><strong>{m.quantity} boîte(s)</strong></div>
            <div><Icon name="calendar" /><span>Péremption</span><strong>{formatDate(m.expiry_date)}</strong></div>
            <div><Icon name="pin" /><span>Gouvernorat</span><strong>{m.governorate}</strong></div>
            <div><Icon name="clipboard" /><span>N° de lot</span><strong className="mono">{m.lot_number}</strong></div>
          </div>
          {m.description && <p>{m.description}</p>}

          {m.rejection_reason && (
            <Notice tone="danger" title={`Refusé par le pharmacien${m.reviewed_at ? ` le ${formatDate(m.reviewed_at, true)}` : ""}`}>
              {m.rejection_reason}
            </Notice>
          )}
          {m.is_mine && m.verification_status === "APPROVED" && m.reviewed_at && (
            <Notice tone="success" title={m.availability === "AVAILABLE" ? "Approuvé et publié dans le catalogue" : "Approuvé par un pharmacien"}>
              Vérifié le {formatDate(m.reviewed_at, true)}.
              {m.availability === "AVAILABLE" && " Les bénéficiaires peuvent maintenant vous le demander : vous recevrez leurs messages."}
              {m.availability === "RESERVED" && " Vous avez accepté une demande : organisez la remise dans la messagerie."}
              {m.availability === "DONATED" && " La remise a été confirmée. Merci pour ce don !"}
            </Notice>
          )}
          {has("PHARMACIST") && m.verification_status !== "PENDING" && (
            <Notice tone="info">Vérification terminée : la suite (demandes, remise) se fait entre le donateur et le bénéficiaire.</Notice>
          )}
          {m.status === "SOUMIS" && m.is_mine && <Notice tone="info" title="En cours de vérification">Un pharmacien va examiner votre dépôt. Il n'est pas encore visible des bénéficiaires.</Notice>}
          {m.alerts?.length > 0 && (
            <Notice tone="warning" title="Aides à la vérification (ne remplacent pas votre examen)">
              <ul>{m.alerts.map((a) => <li key={a.code}>{a.message}</li>)}</ul>
            </Notice>
          )}
          <div className="actions start">
            {has("PHARMACIST") && m.status === "SOUMIS" && <Link to="/pharmacien/verification" className="btn primary"><Icon name="shield" /> Examiner ce dépôt</Link>}
            {m.is_mine && ["SOUMIS", "VALIDE"].includes(m.status) && (
              <button className="btn danger-ghost" onClick={withdraw} disabled={action.busy}><Icon name="trash" /> Retirer mon don</button>
            )}
          </div>
          <ErrorBox error={action.error} />
          {canRequest && <RequestForm resourceType="medication" resourceId={m.id} requiresPrescription={m.requires_prescription} />}
          {has("BENEFICIARY") && m.status === "RESERVE" && !m.is_mine && <Notice tone="info">Ce médicament vient d'être réservé.</Notice>}
        </div>
      </div>
      {has("PHARMACIST", "ADMIN") && (
        <section className="section card">
          <h2>Historique</h2>
          {m.reviewed_at && <p className="muted">Décision pharmaceutique le {formatDate(m.reviewed_at, true)}{m.review_note ? ` — « ${m.review_note} »` : ""}</p>}
          <Timeline resourceId={m.id} />
        </section>
      )}
    </div>
  );
}
