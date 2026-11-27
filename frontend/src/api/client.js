// Client HTTP : jetons JWT, rafraîchissement automatique, messages d'erreur en français.

const STORAGE_KEY = "medshare.session";
let session = readSession();
let refreshing = null;
const listeners = new Set();

function readSession() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || null;
  } catch {
    return null;
  }
}

export function getSession() {
  return session;
}

export function setSession(next) {
  session = next;
  try {
    if (next) localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* stockage indisponible : session en mémoire uniquement */
  }
  listeners.forEach((fn) => fn(next));
}

export function onSessionChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

const FIELD_LABELS = {
  email: "E-mail", password: "Mot de passe", first_name: "Prénom", last_name: "Nom",
  phone: "Téléphone", governorate: "Gouvernorat", roles: "Rôles", license_number: "N° d'inscription à l'Ordre",
  consent: "Consentement", name: "Nom commercial", dci: "DCI", dosage: "Dosage", form: "Forme",
  quantity: "Quantité", lot_number: "N° de lot", expiry_date: "Péremption", packaging_intact: "Emballage",
  requires_cold_chain: "Chaîne du froid", photo: "Photo", donor_attestation: "Attestation",
  checks: "Vérifications", requires_prescription: "Ordonnance", reason_code: "Motif", comment: "Commentaire",
  reason: "Motif", title: "Titre", category: "Catégorie", condition: "État", resource_id: "Ressource",
  prescription_attested: "Ordonnance", status: "Statut", photos: "Photos", body: "Message",
  current_password: "Mot de passe actuel", new_password: "Nouveau mot de passe", new_password_confirm: "Confirmation",
};

function flatten(value) {
  if (Array.isArray(value)) return value.map(flatten).join(" ");
  if (value && typeof value === "object") return Object.values(value).map(flatten).join(" ");
  return String(value ?? "");
}

export const UNREACHABLE =
  "Impossible de joindre MedShare. Vérifiez votre connexion ou que l'application est bien lancée, puis réessayez.";

export function formatError(data, status) {
  if (status === 0) return UNREACHABLE;
  if ([502, 503, 504].includes(status)) return "Service momentanément indisponible. Réessayez dans quelques secondes.";
  if (status === 429) return "Trop de tentatives. Patientez une minute puis réessayez.";
  if (!data) return `Erreur ${status}.`;
  if (typeof data === "string") return data;
  if (data.detail) return flatten(data.detail);
  return Object.entries(data)
    .map(([field, msg]) => (field === "non_field_errors" ? flatten(msg) : `${FIELD_LABELS[field] || field} : ${flatten(msg)}`))
    .join("\n");
}

export class ApiError extends Error {
  constructor(status, data) {
    super(formatError(data, status));
    this.status = status;
    this.data = data;
  }
}

async function parse(res) {
  const text = await res.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return { detail: res.status >= 500 ? "Erreur interne du serveur." : text.slice(0, 200) };
  }
}

export async function refreshSession() {
  if (!session?.refresh) throw new ApiError(401, { detail: "Session expirée, veuillez vous reconnecter." });
  if (!refreshing) {
    refreshing = fetch("/api/auth/refresh/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: session.refresh }),
    })
      .then(async (res) => {
        const data = await parse(res);
        if (!res.ok) {
          setSession(null);
          throw new ApiError(res.status, data);
        }
        setSession({ access: data.access, refresh: data.refresh, user: data.user });
        return data;
      })
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

export async function api(path, { method = "GET", body, form, auth = true, retry = true } = {}) {
  const headers = { Accept: "application/json" };
  let payload;
  if (form) payload = form;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  if (auth && session?.access) headers.Authorization = `Bearer ${session.access}`;

  let res;
  try {
    res = await fetch(path, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, null);
  }
  if (res.status === 401 && auth && retry && session?.refresh) {
    await refreshSession();
    return api(path, { method, body, form, auth, retry: false });
  }
  const data = await parse(res);
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

/**
 * Envoi multipart avec progression (XMLHttpRequest : fetch ne fournit pas la progression d'envoi).
 * onProgress(0..100) est appelé pendant l'envoi des photos.
 */
export function upload(path, form, { method = "POST", onProgress, retry = true } = {}) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(method, path);
    xhr.setRequestHeader("Accept", "application/json");
    if (session?.access) xhr.setRequestHeader("Authorization", `Bearer ${session.access}`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(Math.round((e.loaded / e.total) * 100));
    xhr.onerror = () => reject(new ApiError(0, null));
    xhr.onload = async () => {
      if (xhr.status === 401 && retry && session?.refresh) {
        try {
          await refreshSession();
          resolve(await upload(path, form, { method, onProgress, retry: false }));
        } catch (err) {
          reject(err);
        }
        return;
      }
      let data = null;
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        data = { detail: xhr.status >= 500 ? "Erreur interne du serveur." : xhr.responseText.slice(0, 200) };
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data);
      else reject(new ApiError(xhr.status, data));
    };
    xhr.send(form);
  });
}

/** Vérifie que la passerelle et le service d'authentification répondent. */
export async function checkHealth() {
  try {
    const res = await fetch("/api/auth/health/", { cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}

export function qs(params) {
  const clean = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return clean.length ? `?${new URLSearchParams(clean)}` : "";
}
