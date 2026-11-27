import { useRef, useState } from "react";
import { api, upload } from "../api/client.js";
import Icon from "./Icon.jsx";
import { MAX_PHOTOS, MAX_SIZE } from "./PhotoUploader.jsx";
import { ErrorBox, useAction, useToast } from "./ui.jsx";

/**
 * Gestion des photos d'un article déjà déposé (donateur propriétaire) :
 * ajout de photos supplémentaires et suppression, tant que l'article est modifiable.
 * `base` : ex. "/api/medications/<id>/photos/".
 */
export default function PhotoManager({ urls, base, onUpdated }) {
  const input = useRef(null);
  const toast = useToast();
  const { busy, error, run, setError } = useAction();
  const [progress, setProgress] = useState(null);

  const add = (list) => {
    const files = Array.from(list).filter((f) => ["image/jpeg", "image/png", "image/webp"].includes(f.type) && f.size <= MAX_SIZE);
    if (!files.length) return setError(new Error("Formats acceptés : JPEG, PNG, WEBP (5 Mo max)."));
    if (urls.length + files.length > MAX_PHOTOS) return setError(new Error(`${MAX_PHOTOS} photos maximum par article.`));
    const form = new FormData();
    files.forEach((f) => form.append("photos", f));
    run(() => upload(base, form, { onProgress: setProgress }))
      .then((data) => { toast(`${files.length} photo(s) ajoutée(s).`); onUpdated(data); })
      .catch(() => {})
      .finally(() => setProgress(null));
  };

  const remove = (i) =>
    run(() => api(`${base}${i}/`, { method: "DELETE" }))
      .then((data) => { toast("Photo supprimée."); onUpdated(data); })
      .catch(() => {});

  return (
    <div className="card photo-manager">
      <div className="uploader-head">
        <strong><Icon name="upload" size={16} /> Gérer mes photos</strong>
        <span className="muted small">{urls.length}/{MAX_PHOTOS}</span>
      </div>
      <div className="thumbs">
        {urls.map((u, i) => (
          <figure key={u} className={`thumb ${i === 0 ? "main" : ""}`}>
            <img src={u} alt={`Photo ${i + 1}`} />
            {i === 0 && <span className="thumb-tag">Principale</span>}
            {urls.length > 1 && (
              <button type="button" className="thumb-btn remove" disabled={busy} onClick={() => remove(i)} aria-label={`Supprimer la photo ${i + 1}`}>
                <Icon name="x" size={14} stroke={3} />
              </button>
            )}
          </figure>
        ))}
        {urls.length < MAX_PHOTOS && (
          <button type="button" className="thumb add" disabled={busy} onClick={() => input.current?.click()}>
            <Icon name="plus" size={22} /><span>Ajouter</span>
          </button>
        )}
      </div>
      <input ref={input} type="file" multiple hidden accept="image/jpeg,image/png,image/webp" onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
      {progress != null && <div className="progress"><i style={{ width: `${progress}%` }} /></div>}
      <ErrorBox error={error} />
    </div>
  );
}
