import { useState } from "react";
import { useAuth } from "../../auth/AuthContext.jsx";
import Icon from "../../components/Icon.jsx";
import { EventList } from "../../components/Timeline.jsx";
import { Empty, ErrorBox, Loader, useFetch } from "../../components/ui.jsx";

function isoDay(offset = 0) {
  const d = new Date(Date.now() + offset * 86400000);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

const KINDS = [["", "Tout"], ["medication", "Médicaments"], ["equipment", "Équipements"], ["request", "Demandes"], ["user", "Comptes"]];

export default function History() {
  const { has } = useAuth();
  const [day, setDay] = useState(isoDay());
  const [kind, setKind] = useState("");
  const { data, error, loading } = useFetch(`/api/history/?day=${day}`);
  const items = (data?.results || []).filter((e) => !kind || e.resource_type === kind);

  return (
    <div className="container">
      <div className="page-head">
        <div>
          <p className="eyebrow">Traçabilité</p>
          <h1>Historique des opérations</h1>
          <p className="muted">Journal immuable alimenté par RabbitMQ.{!has("ADMIN") && " Vous voyez le circuit des médicaments."}</p>
        </div>
        <div className="day-picker">
          <button className="icon-btn" onClick={() => setDay(isoDay(Math.round((new Date(day) - new Date(isoDay())) / 86400000) - 1))} aria-label="Jour précédent"><Icon name="arrowLeft" /></button>
          <input type="date" value={day} max={isoDay()} onChange={(e) => setDay(e.target.value)} />
          <button className="icon-btn" disabled={day >= isoDay()} onClick={() => setDay(isoDay(Math.round((new Date(day) - new Date(isoDay())) / 86400000) + 1))} aria-label="Jour suivant"><Icon name="arrowRight" /></button>
        </div>
      </div>
      {has("ADMIN") && (
        <div className="chips">
          {KINDS.map(([k, label]) => <button key={k} className={`chip ${kind === k ? "active" : ""}`} onClick={() => setKind(k)}>{label}</button>)}
        </div>
      )}
      {loading ? <Loader /> : error ? <ErrorBox error={error} /> : !items.length ? <Empty icon="history" title="Journée calme">Aucune opération enregistrée ce jour-là.</Empty> : (
        <div className="card">
          <p className="muted">{items.length} opération(s)</p>
          <EventList items={items} showResource />
        </div>
      )}
    </div>
  );
}
