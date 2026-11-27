import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext.jsx";
import logo from "../assets/logo.jpg";
import Icon from "../components/Icon.jsx";
import { StatCard, useFetch } from "../components/ui.jsx";

const count = (f, pred) => (f.data ? (pred ? f.data.results.filter(pred).length : f.data.count) : null);

function DonorStats() {
  const meds = useFetch("/api/medications/mine/");
  const eq = useFetch("/api/equipment/mine/");
  const inc = useFetch("/api/requests/incoming/");
  return (
    <>
      <StatCard icon="pill" label="Médicaments déposés" value={count(meds)} hint={meds.data && `${count(meds, (m) => m.status === "SOUMIS")} en vérification`} to="/mes-dons" />
      <StatCard icon="wheelchair" label="Équipements publiés" value={count(eq)} tone="navy" to="/mes-dons" />
      <StatCard icon="inbox" label="Demandes à traiter" value={count(inc, (r) => r.viewer.can_decide)} tone="amber" to="/mes-dons" />
    </>
  );
}

function BeneficiaryStats() {
  const reqs = useFetch("/api/requests/mine/");
  return (
    <>
      <StatCard icon="clock" label="Demandes en attente" value={count(reqs, (r) => r.status === "EN_ATTENTE")} tone="amber" to="/mes-demandes" />
      <StatCard icon="handshake" label="Remises à organiser" value={count(reqs, (r) => r.status === "APPROUVEE")} to="/mes-demandes" />
    </>
  );
}

function PharmacistStats() {
  const queue = useFetch("/api/medications/review-queue/");
  const today = useFetch("/api/history/");
  const reviewedToday = today.data
    ? today.data.results.filter((e) => ["medication.validated", "medication.rejected"].includes(e.type)).length
    : null;
  return (
    <>
      <StatCard icon="shield" label="Articles à vérifier" value={count(queue)} tone="amber" to="/pharmacien/verification" />
      <StatCard icon="checkCircle" label="Décisions aujourd'hui" value={reviewedToday} tone="navy" to="/historique" />
    </>
  );
}

function AdminStats() {
  const pending = useFetch("/api/auth/users/?role=PHARMACIST&status=PENDING_VERIFICATION");
  const history = useFetch("/api/history/");
  return (
    <>
      <StatCard icon="users" label="Pharmaciens à vérifier" value={count(pending)} tone="amber" to="/admin/utilisateurs" />
      <StatCard icon="history" label="Opérations aujourd'hui" value={count(history)} tone="navy" to="/historique" />
    </>
  );
}

function Dashboard() {
  const { user, has } = useAuth();
  const hour = new Date().getHours();
  return (
    <section className="container dashboard">
      <div className="welcome">
        <div>
          <p className="eyebrow">{hour < 18 ? "Bonjour" : "Bonsoir"}</p>
          <h1>{user.first_name}, merci d'être là.</h1>
          <p className="muted">Voici l'essentiel de votre activité sur MedShare.</p>
        </div>
        <div className="welcome-actions">
          {has("DONOR") && <Link to="/donner" className="btn primary"><Icon name="plus" /> Faire un don</Link>}
          {has("BENEFICIARY") && <Link to="/catalogue" className="btn ghost"><Icon name="search" /> Trouver une ressource</Link>}
        </div>
      </div>
      <div className="grid stats">
        {has("DONOR") && <DonorStats />}
        {has("BENEFICIARY") && <BeneficiaryStats />}
        {has("PHARMACIST") && <PharmacistStats />}
        {has("ADMIN") && <AdminStats />}
      </div>
    </section>
  );
}

const STEPS_MED = [
  ["upload", "Dépôt", "Boîte scellée, photos, lot et date de péremption."],
  ["shield", "Vérification", "Un pharmacien approuve ou refuse. Rien n'est visible avant."],
  ["mail", "Demande & échange", "Le bénéficiaire demande l'article et discute avec le donateur."],
  ["handshake", "Remise", "Le donateur accepte ; la remise est confirmée par les deux."],
];
const STEPS_EQ = [
  ["upload", "Publication", "Fauteuil, lit, béquilles… visible aussitôt."],
  ["mail", "Demande & échange", "Les bénéficiaires écrivent au donateur."],
  ["checkCircle", "Choix", "Le donateur choisit à qui donner."],
  ["handshake", "Remise", "Confirmée et tracée dans l'historique."],
];

function Steps({ title, icon, steps }) {
  return (
    <div className="card circuit">
      <div className="circuit-head"><span className="stat-icon teal"><Icon name={icon} size={22} /></span><h3>{title}</h3></div>
      <ol className="circuit-steps">
        {steps.map(([ic, t, d]) => (
          <li key={t}><span className="circuit-icon"><Icon name={ic} size={18} /></span><div><strong>{t}</strong><p>{d}</p></div></li>
        ))}
      </ol>
    </div>
  );
}

export default function Home() {
  const { user } = useAuth();
  return (
    <>
      {user ? <Dashboard /> : (
        <section className="hero">
          <div className="container hero-inner">
            <div className="hero-text">
              <span className="pill-tag"><Icon name="sparkles" size={15} /> Plateforme solidaire tunisienne</span>
              <h1>Donnez une <span className="gradient-text">seconde vie</span> aux médicaments et au matériel médical.</h1>
              <p className="lead">
                MedShare relie celles et ceux qui ont des médicaments ou des équipements inutilisés à ceux qui en ont
                besoin, partout en Tunisie — gratuitement et sous le contrôle d'un pharmacien.
              </p>
              <div className="actions start">
                <Link to="/inscription" className="btn primary large">Rejoindre MedShare <Icon name="arrowRight" /></Link>
                <Link to="/connexion" className="btn ghost large">Se connecter</Link>
              </div>
              <ul className="trust">
                <li><Icon name="shield" size={16} /> Validation pharmaceutique</li>
                <li><Icon name="heart" size={16} /> 100 % gratuit</li>
                <li><Icon name="pin" size={16} /> 24 gouvernorats</li>
              </ul>
            </div>
            <div className="hero-visual">
              <div className="hero-card"><img src={logo} alt="MedShare — Donner, partager, prendre soin" /></div>
              <div className="float-card one"><Icon name="checkCircle" /> Doliprane validé par un pharmacien</div>
              <div className="float-card two"><Icon name="handshake" /> Fauteuil roulant remis à Sfax</div>
            </div>
          </div>
        </section>
      )}

      <section className="container section">
        <div className="section-head">
          <p className="eyebrow">Comment ça marche</p>
          <h2>Deux circuits, une même exigence de sécurité</h2>
        </div>
        <div className="grid cards-2">
          <Steps title="Médicaments" icon="pill" steps={STEPS_MED} />
          <Steps title="Équipements médicaux" icon="wheelchair" steps={STEPS_EQ} />
        </div>
      </section>

      <section className="container section">
        <div className="card rules">
          <div>
            <p className="eyebrow">Cadre et sécurité</p>
            <h2>Ce que nous refusons, pour protéger chacun</h2>
            <p className="muted">
              Les alertes automatiques ne sont qu'une aide : <strong>l'approbation d'un médicament est toujours une décision du pharmacien</strong>.
              Le don est gratuit, aucune contrepartie ne doit être demandée.
            </p>
          </div>
          <ul className="rule-list">
            <li><Icon name="x" /> Médicaments entamés ou hors emballage d'origine</li>
            <li><Icon name="x" /> Produits de la chaîne du froid</li>
            <li><Icon name="x" /> Péremption à moins de 3 mois</li>
            <li><Icon name="x" /> Stupéfiants, psychotropes, produits hospitaliers</li>
          </ul>
        </div>
      </section>
    </>
  );
}
