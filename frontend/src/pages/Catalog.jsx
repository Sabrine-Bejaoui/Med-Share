import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { qs } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import { CardCarousel } from "../components/Gallery.jsx";
import Icon from "../components/Icon.jsx";
import { Empty, ErrorBox, GOVERNORATES, SkeletonGrid, formatDate, timeAgo, useFetch } from "../components/ui.jsx";

function SearchBar({ value, onChange, placeholder }) {
  const [q, setQ] = useState(value.q || "");
  useEffect(() => {
    const t = setTimeout(() => q !== (value.q || "") && onChange({ ...value, q }), 300);
    return () => clearTimeout(t);
  }, [q]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="searchbar">
      <Icon name="search" size={20} />
      <input type="search" placeholder={placeholder} value={q} onChange={(e) => setQ(e.target.value)} aria-label="Rechercher" />
      <span className="divider" />
      <Icon name="pin" size={18} />
      <select value={value.governorate || ""} onChange={(e) => onChange({ ...value, governorate: e.target.value })} aria-label="Gouvernorat">
        <option value="">Toute la Tunisie</option>
        {GOVERNORATES.map((g) => <option key={g}>{g}</option>)}
      </select>
    </div>
  );
}

function Results({ path, render, emptyText }) {
  const { data, error, loading } = useFetch(path);
  if (loading) return <SkeletonGrid />;
  if (error) return <ErrorBox error={error} />;
  if (!data.results.length) return <Empty icon="search" title="Aucun résultat">{emptyText}</Empty>;
  return (
    <>
      <p className="result-count">{data.count} résultat{data.count > 1 ? "s" : ""}</p>
      <div className="grid cards-4">{data.results.map(render)}</div>
    </>
  );
}

const medCard = (m) => (
  <Link key={m.id} to={`/medicaments/${m.id}`} className="card item">
    <div className="item-media">
      <CardCarousel urls={m.photo_urls} alt={m.name} />
      {m.requires_prescription && <span className="media-tag warning">Sur ordonnance</span>}
    </div>
    <div className="item-body">
      <h3>{m.name} <span className="muted">{m.dosage}</span></h3>
      <p className="muted">{m.dci}</p>
      <div className="item-meta">
        <span><Icon name="pin" size={14} />{m.governorate}</span>
        <span><Icon name="calendar" size={14} />{formatDate(m.expiry_date)}</span>
        <span><Icon name="box" size={14} />{m.quantity} × {m.form_label}</span>
      </div>
    </div>
    <span className="item-cta">Voir <Icon name="chevronRight" size={16} /></span>
  </Link>
);

const eqCard = (e) => (
  <Link key={e.id} to={`/equipements/${e.id}`} className="card item">
    <div className="item-media">
      <CardCarousel urls={e.photo_urls} alt={e.title} />
      <span className="media-tag">{e.condition_label}</span>
    </div>
    <div className="item-body">
      <h3>{e.title}</h3>
      <p className="muted">{e.category_label}</p>
      <div className="item-meta">
        <span><Icon name="pin" size={14} />{e.governorate}</span>
        <span><Icon name="clock" size={14} />{timeAgo(e.created_at)}</span>
      </div>
    </div>
    <span className="item-cta">Voir <Icon name="chevronRight" size={16} /></span>
  </Link>
);

export default function Catalog() {
  const { has } = useAuth();
  const canSeeMeds = has("BENEFICIARY", "PHARMACIST", "ADMIN");
  const [params, setParams] = useSearchParams();
  const tab = canSeeMeds ? params.get("onglet") || "medicaments" : "equipements";
  const [filters, setFilters] = useState({});
  const meta = useFetch("/api/equipment/meta/");

  const switchTab = (t) => {
    setParams({ onglet: t });
    setFilters({});
  };

  return (
    <div className="container">
      <div className="page-hero">
        <p className="eyebrow">Catalogue solidaire</p>
        <h1>{tab === "medicaments" ? "Médicaments vérifiés" : "Équipements médicaux"}</h1>
        <p className="muted">
          {tab === "medicaments"
            ? "Chaque médicament ci-dessous a été validé par un pharmacien."
            : "Matériel proposé gratuitement par des particuliers, près de chez vous."}
        </p>
        <div className="tabs pills">
          {canSeeMeds && <button className={tab === "medicaments" ? "active" : ""} onClick={() => switchTab("medicaments")}><Icon name="pill" /> Médicaments</button>}
          <button className={tab === "equipements" ? "active" : ""} onClick={() => switchTab("equipements")}><Icon name="wheelchair" /> Équipements</button>
        </div>
        <SearchBar key={tab} value={filters} onChange={setFilters} placeholder={tab === "medicaments" ? "Nom ou molécule (ex. paracétamol)…" : "Fauteuil, lit, béquilles…"} />
        {tab === "equipements" && meta.data && (
          <div className="chips scroll">
            <button className={`chip ${!filters.category ? "active" : ""}`} onClick={() => setFilters({ ...filters, category: "" })}>Tout</button>
            {meta.data.categories.map((c) => (
              <button key={c.code} className={`chip ${filters.category === c.code ? "active" : ""}`} onClick={() => setFilters({ ...filters, category: c.code })}>{c.label}</button>
            ))}
          </div>
        )}
      </div>
      {tab === "medicaments"
        ? <Results path={`/api/medications/${qs(filters)}`} render={medCard} emptyText="Aucun médicament validé ne correspond à votre recherche." />
        : <Results path={`/api/equipment/${qs(filters)}`} render={eqCard} emptyText="Aucun équipement disponible ne correspond à votre recherche." />}
    </div>
  );
}
