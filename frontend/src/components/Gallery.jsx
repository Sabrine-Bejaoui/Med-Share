import { useCallback, useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import { Photo } from "./ui.jsx";

/** Visionneuse plein écran (flèches clavier, Échap pour fermer). */
function Lightbox({ urls, index, onClose, onIndex }) {
  const prev = useCallback(() => onIndex((index - 1 + urls.length) % urls.length), [index, urls.length, onIndex]);
  const next = useCallback(() => onIndex((index + 1) % urls.length), [index, urls.length, onIndex]);
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowLeft") prev();
      if (e.key === "ArrowRight") next();
    };
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = ""; };
  }, [onClose, prev, next]);
  return (
    <div className="lightbox" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <button className="lb-close" onClick={onClose} aria-label="Fermer"><Icon name="x" size={22} /></button>
      {urls.length > 1 && <button className="lb-nav left" onClick={prev} aria-label="Photo précédente"><Icon name="arrowLeft" size={22} /></button>}
      <img src={urls[index]} alt={`Photo ${index + 1}`} />
      {urls.length > 1 && <button className="lb-nav right" onClick={next} aria-label="Photo suivante"><Icon name="arrowRight" size={22} /></button>}
      <span className="lb-count">{index + 1} / {urls.length}</span>
    </div>
  );
}

/** Galerie : grande photo + miniatures + agrandissement. */
export default function Gallery({ urls = [], alt = "" }) {
  const [index, setIndex] = useState(0);
  const [zoom, setZoom] = useState(false);
  useEffect(() => {
    setIndex(0);
  }, [urls.join("|")]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!urls.length) return <Photo src={null} alt={alt} />;
  return (
    <div className="gallery">
      <button type="button" className="gallery-main" onClick={() => setZoom(true)} aria-label="Agrandir la photo">
        <Photo key={urls[index]} src={urls[index]} alt={alt} />
        <span className="gallery-zoom"><Icon name="search" size={15} /> Agrandir</span>
        {urls.length > 1 && <span className="gallery-count">{index + 1} / {urls.length}</span>}
      </button>
      {urls.length > 1 && (
        <div className="gallery-thumbs">
          {urls.map((u, i) => (
            <button type="button" key={u} className={i === index ? "active" : ""} onClick={() => setIndex(i)} aria-label={`Photo ${i + 1}`}>
              <img src={u} alt="" loading="lazy" />
            </button>
          ))}
        </div>
      )}
      {zoom && <Lightbox urls={urls} index={index} onIndex={setIndex} onClose={() => setZoom(false)} />}
    </div>
  );
}

/** Mini-carrousel pour les cartes du catalogue (flèches au survol, sans quitter la liste). */
export function CardCarousel({ urls = [], alt = "" }) {
  const [i, setI] = useState(0);
  if (urls.length <= 1) return <Photo src={urls[0]} alt={alt} />;
  const go = (e, d) => {
    e.preventDefault();
    e.stopPropagation();
    setI((i + d + urls.length) % urls.length);
  };
  return (
    <div className="card-carousel">
      <Photo key={urls[i]} src={urls[i]} alt={alt} />
      <button className="cc-nav left" onClick={(e) => go(e, -1)} aria-label="Photo précédente"><Icon name="arrowLeft" size={16} /></button>
      <button className="cc-nav right" onClick={(e) => go(e, 1)} aria-label="Photo suivante"><Icon name="arrowRight" size={16} /></button>
      <span className="cc-dots">{urls.map((u, k) => <i key={u} className={k === i ? "on" : ""} />)}</span>
    </div>
  );
}
