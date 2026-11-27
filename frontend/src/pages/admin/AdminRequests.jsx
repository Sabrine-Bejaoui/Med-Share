import { useState } from "react";
import Icon from "../../components/Icon.jsx";
import RequestList from "../../components/RequestList.jsx";
import { ErrorBox, STATUS, SkeletonList, useFetch } from "../../components/ui.jsx";

const STATUSES = ["EN_ATTENTE", "APPROUVEE", "REMISE_CONFIRMEE", "REFUSEE", "ANNULEE"];

export default function AdminRequests() {
  const [type, setType] = useState("medication");
  const [status, setStatus] = useState("EN_ATTENTE");
  const { data, error, loading, reload } = useFetch(`/api/requests/all/?resource_type=${type}&status=${status}`);
  return (
    <div className="container">
      <div className="page-head">
        <div><p className="eyebrow">Administration</p><h1>Suivi des demandes</h1></div>
        <div className="segmented">
          <button className={type === "medication" ? "active" : ""} onClick={() => setType("medication")}><Icon name="pill" /> Médicaments</button>
          <button className={type === "equipment" ? "active" : ""} onClick={() => setType("equipment")}><Icon name="wheelchair" /> Équipements</button>
        </div>
      </div>
      <div className="tabs underline">
        {STATUSES.map((s) => <button key={s} className={status === s ? "active" : ""} onClick={() => setStatus(s)}>{STATUS[s][0]}</button>)}
      </div>
      {loading ? <SkeletonList /> : error ? <ErrorBox error={error} /> : (
        <RequestList items={data.results} onChange={reload} emptyTitle="Aucune demande" emptyText="Rien dans cette catégorie." />
      )}
    </div>
  );
}
