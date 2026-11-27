import { useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import RequestList from "../components/RequestList.jsx";
import { ErrorBox, SkeletonList, useFetch } from "../components/ui.jsx";

const FILTERS = [
  ["actives", "En cours", (r) => ["EN_ATTENTE", "APPROUVEE"].includes(r.status)],
  ["terminees", "Terminées", (r) => !["EN_ATTENTE", "APPROUVEE"].includes(r.status)],
  ["toutes", "Toutes", () => true],
];

export default function MyRequests() {
  const { data, error, loading, reload } = useFetch("/api/requests/mine/");
  const [filter, setFilter] = useState("actives");
  const pred = FILTERS.find(([k]) => k === filter)[2];
  return (
    <div className="container">
      <div className="page-head">
        <div>
          <p className="eyebrow">Espace bénéficiaire</p>
          <h1>Mes demandes</h1>
        </div>
        <Link to="/catalogue" className="btn primary"><Icon name="search" /> Parcourir le catalogue</Link>
      </div>
      <div className="tabs underline">
        {FILTERS.map(([k, label]) => (
          <button key={k} className={filter === k ? "active" : ""} onClick={() => setFilter(k)}>
            {label} {data && <span className="count soft">{data.results.filter(FILTERS.find(([x]) => x === k)[2]).length}</span>}
          </button>
        ))}
      </div>
      <p className="muted"><Icon name="info" size={15} /> Une fois votre demande approuvée, ouvrez-la pour voir les coordonnées du donateur et organiser la remise.</p>
      {loading ? <SkeletonList /> : error ? <ErrorBox error={error} /> : (
        <RequestList items={data.results.filter(pred)} onChange={reload} emptyTitle="Rien ici pour l'instant" emptyText="Trouvez un médicament ou un équipement dans le catalogue." />
      )}
    </div>
  );
}
