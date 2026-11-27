import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import Icon from "./Icon.jsx";
import { ErrorBox, useAction, useToast } from "./ui.jsx";

/**
 * « Contacter le donateur / Demander cet article » : crée la demande et la conversation
 * associée (ou rouvre celle qui existe déjà), puis ouvre la messagerie.
 */
export default function RequestForm({ resourceType, resourceId, requiresPrescription }) {
  const navigate = useNavigate();
  const toast = useToast();
  const isMed = resourceType === "medication";
  const [message, setMessage] = useState("Bonjour, je suis intéressé(e) par cet article. Est-il toujours disponible ?");
  const [attested, setAttested] = useState(false);
  const { busy, error, run } = useAction();

  const submit = (e) => {
    e.preventDefault();
    run(async () => {
      const data = await api("/api/requests/", {
        method: "POST",
        body: { resource_type: resourceType, resource_id: resourceId, message, prescription_attested: attested },
      });
      toast(data.message, data.existing ? "info" : "success");
      navigate(`/messages/${data.request.id}`);
    }).catch(() => {});
  };

  return (
    <form className="card form request-panel" onSubmit={submit}>
      <div className="panel-head">
        <span className="stat-icon teal"><Icon name="mail" /></span>
        <div>
          <h3>Demander cet article</h3>
          <p className="muted small">
            {isMed ? "Ce médicament a été vérifié et approuvé par un pharmacien. " : ""}
            Votre message ouvre une conversation privée avec le donateur : vous convenez ensemble de la remise.
          </p>
        </div>
      </div>
      <label className="field">
        <span>Votre premier message au donateur <em className="muted">(modifiable)</em></span>
        <textarea rows={3} maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)}
          placeholder="Bonjour, je suis intéressé(e)… (sans détails médicaux)" />
        <span className="hint right">{message.length}/500</span>
      </label>
      {requiresPrescription && (
        <label className={`choice ${attested ? "checked" : ""}`}>
          <input type="checkbox" checked={attested} onChange={(e) => setAttested(e.target.checked)} required />
          <span className="choice-icon"><Icon name="file" size={20} /></span>
          <span><strong>J'ai une ordonnance valide</strong><small>Médicament sur ordonnance : je la présenterai lors de la remise.</small></span>
          <span className="choice-check"><Icon name="check" size={14} stroke={3} /></span>
        </label>
      )}
      <ErrorBox error={error} />
      <button className="btn primary block" disabled={busy}>
        {busy ? <span className="spinner small" /> : <>Demander cet article <Icon name="arrowRight" /></>}
      </button>
      <p className="hint"><Icon name="shield" size={13} /> Vos coordonnées ne sont pas affichées : vous échangez dans la messagerie MedShare.</p>
    </form>
  );
}
