import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import Icon from "../components/Icon.jsx";
import PasswordChange from "../components/PasswordChange.jsx";
import { EventList } from "../components/Timeline.jsx";
import { Badge, ErrorBox, GOVERNORATES, Loader, ROLE_LABELS, formatDate, initials, useAction, useFetch, useToast } from "../components/ui.jsx";

export default function Profile() {
  const { user, updateUser } = useAuth();
  const toast = useToast();
  const history = useFetch("/api/history/mine/");
  const { busy, error, run } = useAction();
  const [f, setF] = useState({
    first_name: user.first_name, last_name: user.last_name, phone: user.phone || "", governorate: user.governorate || "Tunis",
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  useEffect(() => {
    if (window.location.hash) document.querySelector(window.location.hash)?.scrollIntoView({ behavior: "smooth" });
  }, []);

  const submit = (e) => {
    e.preventDefault();
    run(async () => {
      updateUser(await api("/api/auth/me/", { method: "PATCH", body: { ...f, phone: f.phone.replace(/\s/g, "") } }));
      toast("Profil mis à jour.");
    }).catch(() => {});
  };

  return (
    <div className="container">
      <div className="profile-head card">
        <span className="avatar xl">{initials(user)}</span>
        <div>
          <h1>{user.first_name} {user.last_name}</h1>
          <p className="muted">{user.email} · membre depuis {formatDate(user.created_at)}</p>
          <div className="chips">
            {user.roles.map((r) => <span key={r} className="chip active">{ROLE_LABELS[r]}</span>)}
            <Badge status={user.status} />
            {user.license_number && <span className="chip">N° Ordre {user.license_number}</span>}
          </div>
        </div>
      </div>
      <div className="grid cards-2 section">
        <div className="card">
          <h2><Icon name="user" /> Mes informations</h2>
          <form className="form" onSubmit={submit}>
            <div className="row">
              <label className="field"><span>Prénom</span><input value={f.first_name} onChange={set("first_name")} required /></label>
              <label className="field"><span>Nom</span><input value={f.last_name} onChange={set("last_name")} required /></label>
            </div>
            <div className="row">
              <label className="field"><span>Téléphone</span><input value={f.phone} onChange={set("phone")} placeholder="+216 22 123 456" /></label>
              <label className="field"><span>Gouvernorat</span><select value={f.governorate} onChange={set("governorate")}>{GOVERNORATES.map((g) => <option key={g}>{g}</option>)}</select></label>
            </div>
            <p className="hint"><Icon name="shield" size={13} /> Votre téléphone n'est communiqué qu'à l'autre partie d'une demande approuvée.</p>
            <ErrorBox error={error} />
            <button className="btn primary" disabled={busy}>{busy ? <span className="spinner small" /> : "Enregistrer"}</button>
          </form>
        </div>
        <PasswordChange user={user} />
      </div>
      <div className="section">
        <div className="card">
          <h2><Icon name="history" /> Mon activité</h2>
          {history.loading ? <Loader /> : history.error ? <ErrorBox error={history.error} /> :
            history.data.results.length ? <EventList items={history.data.results.slice(0, 30)} /> : <p className="muted">Aucune opération pour le moment.</p>}
        </div>
      </div>
    </div>
  );
}
