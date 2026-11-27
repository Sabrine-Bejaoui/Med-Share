import { useMemo, useState } from "react";
import { api } from "../../api/client.js";
import Gallery from "../../components/Gallery.jsx";
import Icon from "../../components/Icon.jsx";
import {
  Badge, Empty, ErrorBox, Loader, Modal, Notice, Photo, SkeletonList, formatDate, timeAgo, useAction, useFetch, useToast,
} from "../../components/ui.jsx";

/** Vue d'examen complète : galerie, donateur, détails, description, décision. */
function ReviewModal({ id, meta, initialMode, onClose, onDone }) {
  const { data: m, loading, error } = useFetch(`/api/medications/${id}/`);
  const action = useAction();
  const toast = useToast();
  const [mode, setMode] = useState(initialMode || "validate");
  const [checks, setChecks] = useState({});
  const [prescription, setPrescription] = useState(null);
  const [note, setNote] = useState("");
  const [reasonCode, setReasonCode] = useState("");
  const [comment, setComment] = useState("");

  const done = meta.validation_checklist.filter((c) => checks[c.code]).length;
  const allChecked = done === meta.validation_checklist.length;

  const submit = (e) => {
    e.preventDefault();
    const validate = mode === "validate";
    const call = validate
      ? api(`/api/medications/${id}/validate/`, { method: "POST", body: { checks, requires_prescription: prescription, note } })
      : api(`/api/medications/${id}/reject/`, { method: "POST", body: { reason_code: reasonCode, comment } });
    action.run(() => call).then(() => {
      toast(validate ? `${m.name} approuvé et publié au catalogue. Le donateur est notifié.` : `${m.name} refusé. Le donateur est notifié du motif.`,
        validate ? "success" : "info");
      onDone();
      onClose();
    }).catch(() => {});
  };

  return (
    <Modal title="Examen de l'article" onClose={onClose} wide>
      {loading ? <Loader /> : error ? <ErrorBox error={error} /> : (
        <div className="review">
          <div className="review-left">
            <Gallery urls={m.photo_urls} alt={m.name} />
            <div className="donor-card">
              <span className="avatar">{(m.donor?.first_name || m.donor_name || "?").slice(0, 1)}</span>
              <div>
                <p className="eyebrow">Donateur</p>
                <strong>{m.donor ? `${m.donor.first_name} ${m.donor.last_name}` : m.donor_name || "—"}</strong>
                {m.donor?.email && <span className="small muted"><Icon name="mail" size={13} /> {m.donor.email}</span>}
                {m.donor?.phone && <span className="small muted"><Icon name="phone" size={13} /> {m.donor.phone}</span>}
                <span className="small muted"><Icon name="pin" size={13} /> {m.donor?.governorate || m.governorate}</span>
              </div>
            </div>
          </div>
          <div>
            <div className="row-title"><Badge status={m.verification_status} />{m.alerts?.length > 0 && <span className="badge warning"><i className="dot" />{m.alerts.length} alerte(s)</span>}</div>
            <h2>{m.name} <span className="muted">{m.dosage}</span></h2>
            <p className="lead-sm">{m.dci} · {m.form_label}</p>
            <div className="facts-grid compact">
              <div><Icon name="clipboard" /><span>N° de lot</span><strong className="mono">{m.lot_number}</strong></div>
              <div><Icon name="calendar" /><span>Péremption</span><strong>{formatDate(m.expiry_date)}</strong></div>
              <div><Icon name="box" /><span>Quantité</span><strong>{m.quantity} boîte(s)</strong></div>
              <div><Icon name="clock" /><span>Déposé</span><strong>{formatDate(m.created_at, true)}</strong></div>
              <div><Icon name="shield" /><span>Emballage</span><strong>{m.packaging_intact ? "Scellé (déclaré)" : "Non scellé"}</strong></div>
              <div><Icon name="info" /><span>Conservation</span><strong>{m.requires_cold_chain ? "Chaîne du froid" : "Ambiante (déclaré)"}</strong></div>
            </div>
            <div className="desc-block">
              <span className="field-label">Description du donateur</span>
              <p>{m.description || <em className="muted">Aucune description fournie.</em>}</p>
            </div>
            {m.alerts?.length > 0 && (
              <Notice tone="warning" title="Aides à la vérification — elles ne décident de rien">
                <ul>{m.alerts.map((a) => <li key={a.code}>{a.message}</li>)}</ul>
              </Notice>
            )}

            {m.status !== "SOUMIS" ? (
              <Notice tone="info">Cet article a déjà été examiné.</Notice>
            ) : (
              <>
                <div className="segmented full">
                  <button type="button" className={mode === "validate" ? "active" : ""} onClick={() => setMode("validate")}><Icon name="check" /> Approuver</button>
                  <button type="button" className={mode === "reject" ? "active danger" : ""} onClick={() => setMode("reject")}><Icon name="x" /> Refuser</button>
                </div>
                <form className="form" onSubmit={submit}>
                  {mode === "validate" ? (
                    <>
                      <div className="checklist-head"><strong>J'atteste que :</strong><span className="muted small">{done}/{meta.validation_checklist.length}</span></div>
                      <div className="progress"><i style={{ width: `${(done / meta.validation_checklist.length) * 100}%` }} /></div>
                      {meta.validation_checklist.map((c) => (
                        <label key={c.code} className={`choice compact ${checks[c.code] ? "checked" : ""}`}>
                          <input type="checkbox" checked={!!checks[c.code]} onChange={(e) => setChecks({ ...checks, [c.code]: e.target.checked })} />
                          <span>{c.label}</span>
                          <span className="choice-check"><Icon name="check" size={14} stroke={3} /></span>
                        </label>
                      ))}
                      <span className="field-label">Ordonnance exigée du bénéficiaire ?</span>
                      <div className="segmented">
                        <button type="button" className={prescription === true ? "active" : ""} onClick={() => setPrescription(true)}>Oui, sur ordonnance</button>
                        <button type="button" className={prescription === false ? "active" : ""} onClick={() => setPrescription(false)}>Non</button>
                      </div>
                      <label className="field"><span>Note interne</span><textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></label>
                      <p className="hint"><Icon name="info" size={13} /> Une fois approuvé, l'article est publié et la suite (demandes, remise) se fait entre donateur et bénéficiaire.</p>
                      <button className="btn success large" disabled={!allChecked || prescription === null || action.busy}>
                        {action.busy ? <span className="spinner small" /> : <><Icon name="shield" /> Approuver et publier</>}
                      </button>
                    </>
                  ) : (
                    <>
                      <span className="field-label">Motif du refus *</span>
                      <div className="reason-grid">
                        {meta.rejection_reasons.map((r) => (
                          <button type="button" key={r.code} className={`chip ${reasonCode === r.code ? "active danger" : ""}`} onClick={() => setReasonCode(r.code)}>{r.label}</button>
                        ))}
                      </div>
                      <label className="field"><span>Commentaire pour le donateur{reasonCode === "AUTRE" && " *"}</span>
                        <textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} required={reasonCode === "AUTRE"} />
                      </label>
                      <button className="btn danger large" disabled={!reasonCode || action.busy}>{action.busy ? <span className="spinner small" /> : <><Icon name="x" /> Refuser l'article</>}</button>
                    </>
                  )}
                  <ErrorBox error={action.error} />
                </form>
              </>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}

/** Aperçu compact d'un dépôt : l'essentiel, et les actions à portée de main. */
function ReviewRow({ m, onOpen }) {
  const open = (mode) => (e) => { e.stopPropagation(); onOpen(m.id, mode); };
  return (
    <div className="card review-row" onClick={open("validate")} role="button" tabIndex={0}
      onKeyDown={(e) => e.key === "Enter" && onOpen(m.id, "validate")}>
      <div className="rr-thumb">
        <Photo src={m.photo_url} alt="" />
        {m.photo_urls.length > 1 && <span className="rr-count">{m.photo_urls.length}</span>}
      </div>
      <div className="rr-main">
        <div className="rr-title">
          <strong>{m.name} <span className="muted">{m.dosage}</span></strong>
          {m.alerts.length > 0 && (
            <span className={`rr-alert ${m.alerts.some((a) => a.level === "danger") ? "danger" : ""}`} title={m.alerts.map((a) => a.message).join("\n")}>
              <Icon name="alert" size={13} /> {m.alerts.length}
            </span>
          )}
        </div>
        <div className="rr-meta">
          <span title="Catégorie"><Icon name="pill" size={13} />{m.form_label}</span>
          <span title="Donateur"><Icon name="user" size={13} />{m.donor_name || "—"}</span>
          <span title={formatDate(m.created_at, true)}><Icon name="calendar" size={13} />{formatDate(m.created_at)} · {timeAgo(m.created_at)}</span>
        </div>
      </div>
      <Badge status={m.verification_status} />
      <div className="rr-actions">
        <button className="btn small ghost" onClick={open("validate")}><Icon name="eye" size={15} /> Examiner</button>
        <button className="btn small success icon-only" onClick={open("validate")} title="Approuver" aria-label="Approuver"><Icon name="check" size={16} /></button>
        <button className="btn small danger-ghost icon-only" onClick={open("reject")} title="Refuser" aria-label="Refuser"><Icon name="x" size={16} /></button>
      </div>
    </div>
  );
}

export default function ReviewQueue() {
  const queue = useFetch("/api/medications/review-queue/");
  const meta = useFetch("/api/medications/meta/");
  const [current, setCurrent] = useState(null);
  const [q, setQ] = useState("");
  const [order, setOrder] = useState("oldest");

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const list = (queue.data?.results || []).filter((m) =>
      !needle || `${m.name} ${m.dci} ${m.donor_name || ""} ${m.form_label}`.toLowerCase().includes(needle));
    return order === "oldest" ? list : [...list].reverse();
  }, [queue.data, q, order]);

  return (
    <div className="container">
      <div className="page-head compact-head">
        <div>
          <p className="eyebrow">Espace pharmacien</p>
          <h1>Vérifications {queue.data && <span className="count big">{queue.data.count}</span>}</h1>
        </div>
        <div className="toolbar-inline">
          <div className="input-icon small-input"><Icon name="search" /><input placeholder="Article, molécule, donateur…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <div className="segmented">
            <button className={order === "oldest" ? "active" : ""} onClick={() => setOrder("oldest")}>Plus anciens</button>
            <button className={order === "newest" ? "active" : ""} onClick={() => setOrder("newest")}>Plus récents</button>
          </div>
        </div>
      </div>
      <p className="muted small review-intro">
        <Icon name="shield" size={14} /> Approuvez ou refusez chaque article. Une fois approuvé, il est publié : les demandes et la remise
        se règlent ensuite entre le donateur et le bénéficiaire.
      </p>
      {queue.loading || meta.loading ? <SkeletonList count={6} /> : queue.error ? <ErrorBox error={queue.error} /> :
        !rows.length ? (
          <Empty icon="checkCircle" title={q ? "Aucun résultat" : "Tout est à jour"}>{q ? "Aucun dépôt ne correspond à la recherche." : "Aucun article en attente de vérification."}</Empty>
        ) : (
          <div className="review-list">{rows.map((m) => <ReviewRow key={m.id} m={m} onOpen={(id, mode) => setCurrent({ id, mode })} />)}</div>
        )}
      {current && <ReviewModal id={current.id} initialMode={current.mode} meta={meta.data} onClose={() => setCurrent(null)} onDone={queue.reload} />}
    </div>
  );
}
