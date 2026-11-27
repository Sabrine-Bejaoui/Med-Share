import { useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import RequestList from "../components/RequestList.jsx";
import { Badge, Empty, ErrorBox, Photo, SkeletonList, formatDate, timeAgo, useFetch } from "../components/ui.jsx";

function Items({ path, kind }) {
  const { data, error, loading } = useFetch(path);
  if (loading) return <SkeletonList />;
  if (error) return <ErrorBox error={error} />;
  if (!data.results.length) {
    return <Empty icon="gift" title="Aucun don pour le moment" action={<Link to={`/donner?type=${kind}`} className="btn primary small"><Icon name="plus" /> Faire un don</Link>}>Vos dons apparaîtront ici avec leur statut.</Empty>;
  }
  const base = kind === "medicament" ? "/medicaments" : "/equipements";
  return (
    <div className="list">
      {data.results.map((x) => (
        <Link key={x.id} to={`${base}/${x.id}`} className="card row-card thumb">
          <Photo src={x.photo_url} alt="" />
          <div className="row-main">
            <div className="row-title">
              <span className="title-link">{x.name ? `${x.name} ${x.dosage}` : x.title}</span>
              <span className="status-pair">
                {x.verification_status && x.verification_status !== "NOT_REQUIRED" && <Badge status={x.verification_status} />}
                {x.availability && x.availability !== "UNAVAILABLE" && <Badge status={x.availability} />}
              </span>
            </div>
            <p className="muted small">
              {x.dci || x.category_label} · {x.governorate} · déposé {timeAgo(x.created_at)}
              {x.expiry_date && ` · péremption ${formatDate(x.expiry_date)}`}
            </p>
            {x.rejection_reason && <p className="small danger-text"><Icon name="alert" size={14} /> {x.rejection_reason}</p>}
            {x.removed_reason && <p className="small danger-text"><Icon name="alert" size={14} /> Retiré : {x.removed_reason}</p>}
          </div>
          <Icon name="chevronRight" className="muted" />
        </Link>
      ))}
    </div>
  );
}

export default function MyDonations() {
  const incoming = useFetch("/api/requests/incoming/");
  const [tab, setTab] = useState("demandes");
  const toDecide = incoming.data?.results.filter((r) => r.viewer.can_decide).length || 0;

  return (
    <div className="container">
      <div className="page-head">
        <div>
          <p className="eyebrow">Espace donateur</p>
          <h1>Mes dons</h1>
        </div>
        <Link to="/donner" className="btn primary"><Icon name="plus" /> Nouveau don</Link>
      </div>
      <div className="tabs underline">
        <button className={tab === "demandes" ? "active" : ""} onClick={() => setTab("demandes")}>
          <Icon name="inbox" /> Demandes reçues {toDecide > 0 && <span className="count">{toDecide}</span>}
        </button>
        <button className={tab === "medicaments" ? "active" : ""} onClick={() => setTab("medicaments")}><Icon name="pill" /> Médicaments</button>
        <button className={tab === "equipements" ? "active" : ""} onClick={() => setTab("equipements")}><Icon name="wheelchair" /> Équipements</button>
      </div>

      {tab === "demandes" && (
        <>
          <p className="muted">Vous acceptez ou refusez chaque demande, et organisez la remise avec le bénéficiaire dans la messagerie.</p>
          {incoming.loading ? <SkeletonList /> : incoming.error ? <ErrorBox error={incoming.error} /> : (
            <RequestList items={incoming.data.results} onChange={incoming.reload} emptyTitle="Aucune demande reçue" emptyText="Les demandes des bénéficiaires apparaîtront ici." />
          )}
        </>
      )}
      {tab === "medicaments" && <Items path="/api/medications/mine/" kind="medicament" />}
      {tab === "equipements" && <Items path="/api/equipment/mine/" kind="equipement" />}
    </div>
  );
}
