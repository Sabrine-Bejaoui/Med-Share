import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import Icon from "../components/Icon.jsx";
import {
  Badge, Empty, ErrorBox, Loader, ReasonModal, SkeletonList, formatDate, timeAgo, useAction, useFetch, useToast,
} from "../components/ui.jsx";

const POLL_MS = 4000;

function Avatar({ name, tone }) {
  return <span className={`avatar ${tone || ""}`}>{(name || "?").slice(0, 1).toUpperCase()}</span>;
}

function other(c) {
  return c.viewer.is_donor ? { name: c.participants?.beneficiary, role: "Bénéficiaire" } : { name: c.participants?.donor, role: "Donateur" };
}

function ConversationList({ items, activeId }) {
  const [q, setQ] = useState("");
  const shown = items.filter((c) => !q || `${c.resource_name} ${other(c).name}`.toLowerCase().includes(q.toLowerCase()));
  return (
    <aside className="conv-list">
      <div className="conv-list-head">
        <h2>Messages</h2>
        <div className="input-icon"><Icon name="search" /><input placeholder="Rechercher…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      </div>
      {!shown.length && <p className="muted center small">Aucune conversation.</p>}
      <ul>
        {shown.map((c) => {
          const o = other(c);
          return (
            <li key={c.id}>
              <Link to={`/messages/${c.id}`} className={`conv-item ${c.id === activeId ? "active" : ""} ${c.unread ? "unread" : ""}`}>
                <span className="conv-thumb">
                  {c.resource_photo_url ? <img src={c.resource_photo_url} alt="" /> : <Icon name={c.resource_type === "medication" ? "pill" : "wheelchair"} />}
                </span>
                <span className="conv-main">
                  <span className="conv-top">
                    <strong>{c.resource_name}</strong>
                    <span className="conv-time">{c.last_message ? timeAgo(c.last_message.at) : timeAgo(c.created_at)}</span>
                  </span>
                  <span className="conv-sub">{o.role} · {o.name}</span>
                  <span className="conv-preview">
                    {c.last_message ? `${c.last_message.from_me ? "Vous : " : ""}${c.last_message.preview}` : <em>{c.messaging?.open ? "Aucun message" : "Discussion pas encore ouverte"}</em>}
                  </span>
                </span>
                {c.unread > 0 && <span className="count">{c.unread}</span>}
              </Link>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}

function Thread({ id, onActivity }) {
  const navigate = useNavigate();
  const toast = useToast();
  const [conv, setConv] = useState(null);
  const [messages, setMessages] = useState([]);
  const [error, setError] = useState(null);
  const [text, setText] = useState("");
  const [modal, setModal] = useState(null);
  const send = useAction();
  const act = useAction();
  const bottom = useRef(null);
  const lastId = useRef(null);

  const load = useCallback(async (full = false) => {
    try {
      const after = !full && lastId.current ? `?after=${lastId.current}` : "";
      const data = await api(`/api/requests/${id}/messages/${after}`);
      setConv(data.conversation);
      setMessages((prev) => {
        const base = full ? [] : prev;
        const merged = [...base, ...data.results.filter((m) => !base.some((p) => p.id === m.id))];
        // Mise à jour des accusés de lecture sur mes messages déjà affichés
        const readUntil = data.other_last_read_at ? new Date(data.other_last_read_at) : null;
        return merged.map((m) => (m.from_me && readUntil && new Date(m.created_at) <= readUntil ? { ...m, read: true } : m));
      });
      if (data.results.length) lastId.current = data.results[data.results.length - 1].id;
      setError(null);
    } catch (err) {
      setError(err);
    }
  }, [id]);

  useEffect(() => {
    lastId.current = null;
    setMessages([]);
    setConv(null);
    load(true).then(onActivity);
    const timer = setInterval(() => load(false), POLL_MS);
    return () => clearInterval(timer);
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  // Accolades obligatoires : scrollIntoView peut renvoyer une promesse, qu'un effet ne doit pas retourner.
  useLayoutEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [messages.length]);

  if (error && !conv) return <div className="thread"><ErrorBox error={error} /><Link to="/messages">← Retour aux conversations</Link></div>;
  if (!conv) return <div className="thread"><Loader /></div>;

  const v = conv.viewer;
  const o = other(conv);
  const isMed = conv.resource_type === "medication";
  const resourceLink = isMed ? `/medicaments/${conv.resource_id}` : `/equipements/${conv.resource_id}`;

  const submit = (e) => {
    e?.preventDefault();
    const body = text.trim();
    if (!body) return;
    send.run(() => api(`/api/requests/${id}/messages/`, { method: "POST", body: { body } }))
      .then((msg) => {
        setText("");
        setMessages((m) => [...m, msg]);
        lastId.current = msg.id;
        onActivity();
      })
      .catch(() => {});
  };
  const decide = (verb, message) =>
    act.run(() => api(`/api/requests/${id}/${verb}/`, { method: "POST", body: {} }))
      .then(() => { toast(message); load(true); onActivity(); }).catch(() => {});
  const post = (verb, body) => api(`/api/requests/${id}/${verb}/`, { method: "POST", body }).then(() => { load(true); onActivity(); });

  let lastDay = null;
  return (
    <section className="thread">
      <header className="thread-head">
        <button className="icon-btn back-mobile" onClick={() => navigate("/messages")} aria-label="Retour"><Icon name="arrowLeft" /></button>
        <Link to={resourceLink} className="thread-article">
          <span className="conv-thumb big">{conv.resource_photo_url ? <img src={conv.resource_photo_url} alt="" /> : <Icon name="box" />}</span>
          <span>
            <strong>{conv.resource_name}</strong>
            <span className="muted small"><Icon name="pin" size={12} /> {conv.governorate} · {isMed ? "Médicament" : "Équipement"}</span>
          </span>
        </Link>
        <div className="thread-meta">
          <Badge status={conv.status} />
          <span className="small muted">avec <strong>{o.name}</strong> ({o.role.toLowerCase()})</span>
        </div>
      </header>

      <div className="thread-actions">
        {v.can_decide && (
          <>
            <button className="btn small success" disabled={act.busy} onClick={() => decide("approve", "Demande acceptée.")}><Icon name="check" size={15} /> Accepter la demande</button>
            <button className="btn small danger-ghost" onClick={() => setModal("reject")}><Icon name="x" size={15} /> Refuser</button>
          </>
        )}
        {v.can_complete && (
          <button className="btn small primary" disabled={act.busy} onClick={() => decide("complete", "Remise confirmée. Merci !")}>
            <Icon name="handshake" size={15} /> {v.is_donor ? "Confirmer la remise" : "Confirmer la réception"}
          </button>
        )}
        {v.can_cancel && <button className="btn small danger-ghost" onClick={() => setModal("cancel")}>Annuler ma demande</button>}
        <Link to={`/demandes/${id}`} className="btn small ghost"><Icon name="info" size={15} /> Détails de la demande</Link>
      </div>
      <ErrorBox error={act.error} />

      <div className="messages" aria-live="polite">
        <div className="msg-system">
          <Icon name="shield" size={14} />
          Conversation privée entre le donateur et le bénéficiaire. Le don est gratuit : ne versez jamais d'argent.
          {isMed && conv.requires_prescription && " Médicament sur ordonnance : présentez-la lors de la remise."}
        </div>
        {messages.map((m) => {
          const day = formatDate(m.created_at);
          const sep = day !== lastDay;
          lastDay = day;
          return (
            <div key={m.id}>
              {sep && <div className="day-sep"><span>{day}</span></div>}
              <div className={`msg ${m.from_me ? "mine" : "theirs"}`}>
                {!m.from_me && <Avatar name={o.name} />}
                <div className="bubble">
                  <span className="msg-author">{m.from_me ? "Vous" : `${o.name} · ${m.sender_role === "donor" ? "donateur" : "bénéficiaire"}`}</span>
                  <p>{m.body}</p>
                  <span className="msg-meta">
                    {new Date(m.created_at).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}
                    {m.from_me && <span className={`ticks ${m.read ? "read" : ""}`} title={m.read ? "Lu" : "Envoyé"}>{m.read ? "✓✓" : "✓"}</span>}
                  </span>
                </div>
              </div>
            </div>
          );
        })}
        {!messages.length && conv.messaging?.open && (
          <Empty icon="mail" title="Démarrez la conversation">Présentez-vous et proposez un moyen de remise (lieu public, horaires…).</Empty>
        )}
        <div ref={bottom} />
      </div>

      {conv.messaging?.open ? (
        <form className="composer" onSubmit={submit}>
          <textarea rows={1} value={text} maxLength={2000} placeholder="Écrivez votre message…"
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
          <button className="btn primary" disabled={send.busy || !text.trim()} aria-label="Envoyer">
            {send.busy ? <span className="spinner small" /> : <Icon name="arrowRight" />}
          </button>
        </form>
      ) : (
        <div className="composer closed"><Icon name="clock" size={16} /> {conv.messaging?.reason}</div>
      )}
      <ErrorBox error={send.error} />

      {modal === "reject" && (
        <ReasonModal title="Refuser la demande" label="Motif (communiqué au bénéficiaire)" confirmLabel="Refuser" danger
          success="Demande refusée." onClose={() => setModal(null)} onConfirm={(reason) => post("reject", { reason })} />
      )}
      {modal === "cancel" && (
        <ReasonModal title="Annuler ma demande" label="Raison (facultatif)" required={false} confirmLabel="Annuler la demande" danger
          success="Demande annulée." onClose={() => setModal(null)} onConfirm={(reason) => post("cancel", { reason })} />
      )}
    </section>
  );
}

export default function Messages() {
  const { id } = useParams();
  const list = useFetch("/api/requests/conversations/");
  const reload = list.reload;
  useEffect(() => {
    const t = setInterval(reload, 15000);
    return () => clearInterval(t);
  }, [reload]);

  return (
    <div className="container">
      <div className={`messenger ${id ? "has-thread" : ""}`}>
        {list.loading && !list.data ? <aside className="conv-list"><SkeletonList /></aside>
          : list.error ? <aside className="conv-list"><ErrorBox error={list.error} /></aside>
          : <ConversationList items={list.data.results} activeId={id} />}
        {id ? <Thread id={id} onActivity={reload} /> : (
          <section className="thread empty-thread">
            <Empty icon="mail" title="Vos conversations">
              Choisissez une conversation, ou trouvez un article dans le <Link to="/catalogue">catalogue</Link> et cliquez sur « Contacter le donateur ».
            </Empty>
          </section>
        )}
      </div>
    </div>
  );
}
