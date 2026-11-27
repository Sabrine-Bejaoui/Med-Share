import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { upload } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import Icon from "../components/Icon.jsx";
import PhotoUploader from "../components/PhotoUploader.jsx";
import { ErrorBox, Loader, Notice, formatDate, useAction, useFetch, useToast } from "../components/ui.jsx";

function toForm(fields, photos) {
  const form = new FormData();
  Object.entries(fields).forEach(([k, v]) => form.append(k, typeof v === "boolean" ? String(v) : v));
  photos.forEach((p) => form.append("photos", p));
  return form;
}

function Section({ n, title, children }) {
  return (
    <fieldset className="form-section">
      <legend><span className="section-num">{n}</span>{title}</legend>
      {children}
    </fieldset>
  );
}

function Toggle({ checked, onChange, children, tone }) {
  return (
    <label className={`toggle-row ${tone || ""}`}>
      <span className="toggle"><input type="checkbox" checked={checked} onChange={onChange} /><i /></span>
      <span>{children}</span>
    </label>
  );
}

function MedicationForm({ governorate }) {
  const navigate = useNavigate();
  const toast = useToast();
  const meta = useFetch("/api/medications/meta/");
  const { busy, error, run, setError } = useAction();
  const [photos, setPhotos] = useState([]);
  const [progress, setProgress] = useState(null);
  const [f, setF] = useState({
    name: "", dci: "", dosage: "", form: "COMPRIME", quantity: 1, lot_number: "", expiry_date: "",
    governorate, description: "", packaging_intact: false, requires_cold_chain: false, donor_attestation: false,
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  if (meta.loading) return <Loader />;
  const m = meta.data;

  const submit = (e) => {
    e.preventDefault();
    if (!photos.length) return setError(new Error("Ajoutez au moins une photo de la boîte."));
    run(async () => {
      const data = await upload("/api/medications/", toForm(f, photos), { onProgress: setProgress });
      toast("Médicament déposé ! Un pharmacien va le vérifier.");
      navigate(`/medicaments/${data.medication.id}`);
    }).catch(() => {}).finally(() => setProgress(null));
  };

  return (
    <form className="form" onSubmit={submit}>
      <Notice tone="info" title="Conditions d'acceptation">
        Médicament <strong>non entamé</strong>, dans son <strong>emballage d'origine scellé</strong>, conservé à température
        ambiante et périmant après le <strong>{formatDate(m.min_expiry_date)}</strong>.
      </Notice>
      <Section n="1" title="Le médicament">
        <div className="row">
          <label className="field"><span>Nom commercial *</span><input value={f.name} onChange={set("name")} required maxLength={120} placeholder="ex. Doliprane" /></label>
          <label className="field"><span>Molécule (DCI) *</span><input value={f.dci} onChange={set("dci")} required maxLength={120} placeholder="ex. Paracétamol" /></label>
        </div>
        <div className="row three">
          <label className="field"><span>Dosage *</span><input value={f.dosage} onChange={set("dosage")} required maxLength={60} placeholder="ex. 1000 mg" /></label>
          <label className="field"><span>Forme *</span><select value={f.form} onChange={set("form")}>{m.forms.map((x) => <option key={x.code} value={x.code}>{x.label}</option>)}</select></label>
          <label className="field"><span>Boîtes *</span>
            <div className="stepper-input">
              <button type="button" onClick={() => setF({ ...f, quantity: Math.max(1, Number(f.quantity) - 1) })}>−</button>
              <input type="number" min={1} max={50} value={f.quantity} onChange={set("quantity")} required />
              <button type="button" onClick={() => setF({ ...f, quantity: Math.min(50, Number(f.quantity) + 1) })}>+</button>
            </div>
          </label>
        </div>
      </Section>
      <Section n="2" title="Traçabilité">
        <div className="row three">
          <label className="field"><span>N° de lot *</span><input value={f.lot_number} onChange={set("lot_number")} required placeholder="imprimé sur la boîte" /></label>
          <label className="field"><span>Péremption *</span><input type="date" min={m.min_expiry_date} value={f.expiry_date} onChange={set("expiry_date")} required /></label>
          <label className="field"><span>Gouvernorat *</span><select value={f.governorate} onChange={set("governorate")}>{m.governorates.map((g) => <option key={g}>{g}</option>)}</select></label>
        </div>
        <span className="field-label">Photos * <em className="muted">(face avant, lot et date de péremption lisibles)</em></span>
        <PhotoUploader files={photos} onChange={setPhotos} progress={progress} />
        <label className="field"><span>Description <em className="muted">(facultatif)</em></span><textarea rows={2} maxLength={1000} value={f.description} onChange={set("description")} /></label>
      </Section>
      <Section n="3" title="Déclarations">
        <Toggle checked={f.packaging_intact} onChange={set("packaging_intact")}>L'emballage d'origine est <strong>scellé et intact</strong> *</Toggle>
        <Toggle checked={f.requires_cold_chain} onChange={set("requires_cold_chain")} tone={f.requires_cold_chain ? "danger" : ""}>Ce médicament se conserve au <strong>réfrigérateur</strong></Toggle>
        {f.requires_cold_chain && <Notice tone="danger">Les médicaments nécessitant la chaîne du froid ne peuvent pas être donnés.</Notice>}
        <Toggle checked={f.donor_attestation} onChange={set("donor_attestation")}>J'atteste que ce médicament m'appartient, n'a pas été ouvert et a été conservé selon la notice. Le don est gratuit. *</Toggle>
      </Section>
      <ErrorBox error={error} />
      <button className="btn primary large" disabled={busy}>{busy ? <span className="spinner small" /> : <><Icon name="upload" /> Déposer le médicament</>}</button>
    </form>
  );
}

function EquipmentForm({ governorate }) {
  const navigate = useNavigate();
  const toast = useToast();
  const meta = useFetch("/api/equipment/meta/");
  const { busy, error, run, setError } = useAction();
  const [photos, setPhotos] = useState([]);
  const [progress, setProgress] = useState(null);
  const [f, setF] = useState({ title: "", category: "FAUTEUIL_ROULANT", condition: "BON", governorate, description: "", donor_attestation: false });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  if (meta.loading) return <Loader />;
  const m = meta.data;

  const submit = (e) => {
    e.preventDefault();
    if (!photos.length) return setError(new Error("Ajoutez au moins une photo de l'équipement."));
    run(async () => {
      const data = await upload("/api/equipment/", toForm(f, photos), { onProgress: setProgress });
      toast("Annonce publiée : elle est visible dès maintenant !");
      navigate(`/equipements/${data.equipment.id}`);
    }).catch(() => {}).finally(() => setProgress(null));
  };

  return (
    <form className="form" onSubmit={submit}>
      <Notice tone="info">Votre annonce est visible immédiatement. Vous choisirez vous-même à qui donner parmi les demandes reçues.</Notice>
      <Section n="1" title="L'équipement">
        <label className="field"><span>Titre *</span><input value={f.title} onChange={set("title")} required maxLength={120} placeholder="ex. Fauteuil roulant pliable" /></label>
        <span className="field-label">Catégorie *</span>
        <div className="chips wrap">
          {m.categories.map((c) => (
            <button type="button" key={c.code} className={`chip ${f.category === c.code ? "active" : ""}`} onClick={() => setF({ ...f, category: c.code })}>{c.label}</button>
          ))}
        </div>
        <span className="field-label">État *</span>
        <div className="segmented">
          {m.conditions.map((c) => (
            <button type="button" key={c.code} className={f.condition === c.code ? "active" : ""} onClick={() => setF({ ...f, condition: c.code })}>{c.label}</button>
          ))}
        </div>
      </Section>
      <Section n="2" title="Photo et détails">
        <span className="field-label">Photos * <em className="muted">(sous plusieurs angles)</em></span>
        <PhotoUploader files={photos} onChange={setPhotos} progress={progress} />
        <div className="row">
          <label className="field"><span>Gouvernorat *</span><select value={f.governorate} onChange={set("governorate")}>{m.governorates.map((g) => <option key={g}>{g}</option>)}</select></label>
        </div>
        <label className="field"><span>Description</span><textarea rows={3} maxLength={1500} value={f.description} onChange={set("description")} placeholder="Dimensions, accessoires, disponibilités pour la remise…" /></label>
      </Section>
      <Section n="3" title="Déclaration">
        <Toggle checked={f.donor_attestation} onChange={set("donor_attestation")}>J'atteste que cet équipement m'appartient, est propre et fonctionne. Le don est gratuit. *</Toggle>
      </Section>
      <ErrorBox error={error} />
      <button className="btn primary large" disabled={busy}>{busy ? <span className="spinner small" /> : <><Icon name="upload" /> Publier l'annonce</>}</button>
    </form>
  );
}

export default function Donate() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const tab = params.get("type") || "medicament";
  return (
    <div className="container narrow wide-form">
      <div className="page-hero compact">
        <p className="eyebrow">Faire un don</p>
        <h1>Que souhaitez-vous donner ?</h1>
      </div>
      <div className="choices two">
        <button type="button" className={`choice ${tab === "medicament" ? "checked" : ""}`} onClick={() => setParams({ type: "medicament" })}>
          <span className="choice-icon"><Icon name="pill" size={22} /></span><span><strong>Un médicament</strong><small>Vérifié par un pharmacien avant publication</small></span>
        </button>
        <button type="button" className={`choice ${tab === "equipement" ? "checked" : ""}`} onClick={() => setParams({ type: "equipement" })}>
          <span className="choice-icon"><Icon name="wheelchair" size={22} /></span><span><strong>Un équipement</strong><small>Publié immédiatement</small></span>
        </button>
      </div>
      <div className="card">
        {tab === "medicament" ? <MedicationForm governorate={user.governorate || "Tunis"} /> : <EquipmentForm governorate={user.governorate || "Tunis"} />}
      </div>
    </div>
  );
}
