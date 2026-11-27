import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import Icon from "../components/Icon.jsx";
import Gallery from "../components/Gallery.jsx";
import PhotoManager from "../components/PhotoManager.jsx";
import RequestForm from "../components/RequestForm.jsx";
import Timeline from "../components/Timeline.jsx";
import { Badge, ErrorBox, Loader, Notice, ReasonModal, Stepper, formatDate, useAction, useFetch, useToast } from "../components/ui.jsx";

const FLOW = ["Publié", "Réservé", "Remis"];
const STEP = { DISPONIBLE: 1, RESERVE: 2, REMIS: 3, RETIRE: 1 };

export default function EquipmentDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { has } = useAuth();
  const { data: e, error, loading, reload } = useFetch(`/api/equipment/${id}/`);
  const action = useAction();
  const [removing, setRemoving] = useState(false);

  if (loading) return <Loader />;
  if (error) return <div className="container narrow"><ErrorBox error={error} /><Link to="/catalogue?onglet=equipements">← Catalogue</Link></div>;

  const withdraw = () =>
    action.run(() => api(`/api/equipment/${id}/withdraw/`, { method: "POST", body: {} }))
      .then(() => { toast("Annonce retirée."); reload(); }).catch(() => {});

  return (
    <div className="container">
      <button className="back-btn" onClick={() => navigate(-1)}><Icon name="arrowLeft" size={16} /> Retour</button>
      <div className="detail">
        <div className="detail-media">
          <Gallery urls={e.photo_urls} alt={e.title} />
          {e.is_mine && e.status === "DISPONIBLE" && <PhotoManager urls={e.photo_urls} base={`/api/equipment/${e.id}/photos/`} onUpdated={reload} />}
        </div>
        <div className="detail-info">
          <div className="row-title"><Badge status={e.availability} /><span className="badge neutral"><i className="dot" />{e.condition_label}</span></div>
          <h1>{e.title}</h1>
          <p className="lead-sm">{e.category_label}</p>
          {e.is_mine && <Stepper steps={FLOW} current={STEP[e.status] ?? 0} failed={e.status === "RETIRE"} />}
          <div className="facts-grid">
            <div><Icon name="pin" /><span>Gouvernorat</span><strong>{e.governorate}</strong></div>
            <div><Icon name="calendar" /><span>Publié le</span><strong>{formatDate(e.created_at)}</strong></div>
          </div>
          {e.description && <p>{e.description}</p>}
          {e.removed_reason && <Notice tone="danger" title="Annonce retirée par l'administrateur">{e.removed_reason}</Notice>}
          {e.is_mine && <Notice tone="info">Vous recevez les demandes dans <Link to="/mes-dons">Mes dons</Link> et choisissez vous-même à qui donner.</Notice>}
          <div className="actions start">
            {e.is_mine && e.status === "DISPONIBLE" && <button className="btn danger-ghost" onClick={withdraw} disabled={action.busy}><Icon name="trash" /> Retirer mon annonce</button>}
            {has("ADMIN") && e.status === "DISPONIBLE" && <button className="btn danger-ghost" onClick={() => setRemoving(true)}><Icon name="shield" /> Retirer (modération)</button>}
          </div>
          <ErrorBox error={action.error} />
          {has("BENEFICIARY") && !e.is_mine && e.status === "DISPONIBLE" && (
            <RequestForm resourceType="equipment" resourceId={e.id} requiresPrescription={false} />
          )}
        </div>
      </div>
      {has("ADMIN") && (
        <section className="section card">
          <h2>Historique</h2>
          <Timeline resourceId={e.id} />
        </section>
      )}
      {removing && (
        <ReasonModal title="Retirer cette annonce" label="Motif (communiqué au donateur)" confirmLabel="Retirer" danger
          success="Annonce retirée." onClose={() => setRemoving(false)}
          onConfirm={(reason) => api(`/api/equipment/${id}/remove/`, { method: "POST", body: { reason } }).then(reload)} />
      )}
    </div>
  );
}
