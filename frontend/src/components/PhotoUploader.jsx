import { useEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";

export const MAX_PHOTOS = 6;
export const MAX_SIZE = 5 * 1024 * 1024;
const TYPES = ["image/jpeg", "image/png", "image/webp"];

/**
 * Sélection de plusieurs photos : glisser-déposer, bouton « Ajouter des photos »,
 * aperçus, suppression, choix de la photo principale, validation (format, taille, nombre).
 * `files` : File[] (la première est la photo principale).
 */
export default function PhotoUploader({ files, onChange, max = MAX_PHOTOS, progress, hint }) {
  const [over, setOver] = useState(false);
  const [errors, setErrors] = useState([]);
  const [previews, setPreviews] = useState([]);
  const input = useRef(null);

  useEffect(() => {
    const urls = files.map((f) => URL.createObjectURL(f));
    setPreviews(urls);
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [files]);

  const add = (list) => {
    const errs = [];
    const accepted = [];
    for (const f of Array.from(list)) {
      if (!TYPES.includes(f.type)) errs.push(`« ${f.name} » : format non accepté (JPEG, PNG ou WEBP).`);
      else if (f.size > MAX_SIZE) errs.push(`« ${f.name} » : dépasse 5 Mo.`);
      else if (files.length + accepted.length >= max) { errs.push(`${max} photos maximum.`); break; }
      else accepted.push(f);
    }
    setErrors(errs);
    if (accepted.length) onChange([...files, ...accepted]);
  };

  const remove = (i) => onChange(files.filter((_, idx) => idx !== i));
  const makeMain = (i) => onChange([files[i], ...files.filter((_, idx) => idx !== i)]);
  const full = files.length >= max;

  return (
    <div className="uploader">
      {!full && (
        <div
          className={`dropzone ${over ? "over" : ""} ${files.length ? "compact" : ""}`}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); add(e.dataTransfer.files); }}
          onClick={() => input.current?.click()}
          role="button" tabIndex={0}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
        >
          <input ref={input} type="file" accept={TYPES.join(",")} multiple hidden
            onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
          <span className="dz-icon"><Icon name="upload" size={24} /></span>
          <strong>{files.length ? "Ajouter d'autres photos" : "Glissez vos photos ici"}</strong>
          <span className="muted small">{hint || `JPEG, PNG ou WEBP · 5 Mo max par photo · ${max} photos max`}</span>
          <span className="btn small ghost"><Icon name="plus" size={15} /> Ajouter des photos</span>
        </div>
      )}

      {files.length > 0 && (
        <>
          <div className="uploader-head">
            <strong>{files.length} photo{files.length > 1 ? "s" : ""} sélectionnée{files.length > 1 ? "s" : ""}</strong>
            <span className="muted small">{files.length}/{max} · la première est la photo principale</span>
          </div>
          <div className="thumbs">
            {files.map((f, i) => (
              <figure key={`${f.name}-${f.size}-${i}`} className={`thumb ${i === 0 ? "main" : ""}`}>
                {previews[i] && <img src={previews[i]} alt={f.name} />}
                {i === 0 ? <span className="thumb-tag">Principale</span> : (
                  <button type="button" className="thumb-btn star" onClick={() => makeMain(i)} title="Définir comme photo principale">
                    <Icon name="sparkles" size={14} />
                  </button>
                )}
                <button type="button" className="thumb-btn remove" onClick={() => remove(i)} aria-label={`Retirer ${f.name}`}>
                  <Icon name="x" size={14} stroke={3} />
                </button>
                <figcaption>{(f.size / 1024 / 1024).toFixed(1)} Mo</figcaption>
              </figure>
            ))}
          </div>
        </>
      )}

      {progress != null && (
        <div className="upload-progress">
          <div className="progress"><i style={{ width: `${progress}%` }} /></div>
          <span className="small muted">{progress < 100 ? `Envoi des photos… ${progress} %` : "Traitement des photos…"}</span>
        </div>
      )}
      {errors.length > 0 && (
        <ul className="field-errors">{errors.map((e) => <li key={e}><Icon name="alert" size={14} /> {e}</li>)}</ul>
      )}
    </div>
  );
}
