import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api, getSession, onSessionChange, refreshSession, setSession } from "../api/client.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setLocal] = useState(getSession());
  const [ready, setReady] = useState(false);

  useEffect(() => onSessionChange(setLocal), []);

  // Au chargement : on vérifie la session (et on récupère un profil à jour).
  useEffect(() => {
    if (!getSession()) {
      setReady(true);
      return;
    }
    refreshSession()
      .catch(() => setSession(null))
      .finally(() => setReady(true));
  }, []);

  const login = useCallback(async (email, password) => {
    const data = await api("/api/auth/login/", { method: "POST", body: { email, password }, auth: false });
    setSession({ access: data.access, refresh: data.refresh, user: data.user });
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    const current = getSession();
    setSession(null);
    if (current?.refresh) {
      api("/api/auth/logout/", { method: "POST", body: { refresh: current.refresh }, auth: false }).catch(() => {});
    }
  }, []);

  // Relit rôles et statut (ex. pharmacien qui vient d'être activé).
  const reload = useCallback(async () => (await refreshSession()).user, []);

  const updateUser = useCallback((user) => {
    const current = getSession();
    if (current) setSession({ ...current, user });
  }, []);

  const value = useMemo(() => {
    const user = session?.user || null;
    const roles = new Set(user?.roles || []);
    const active = user?.status === "ACTIVE";
    return {
      ready,
      user,
      active,
      login,
      logout,
      reload,
      updateUser,
      has: (...wanted) => active && wanted.some((r) => roles.has(r)),
    };
  }, [session, ready, login, logout, reload, updateUser]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}

export function RequireAuth({ roles, children }) {
  const { ready, user, has } = useAuth();
  const location = useLocation();
  if (!ready) return <div className="loader">Chargement…</div>;
  if (!user) return <Navigate to="/connexion" state={{ from: location.pathname }} replace />;
  if (roles && !has(...roles)) {
    return (
      <div className="container narrow">
        <div className="notice warning">
          <strong>Accès réservé.</strong> Cette page est réservée aux rôles : {roles.join(", ")}.
          {user.status !== "ACTIVE" && " Votre compte n'est pas encore actif."}
        </div>
      </div>
    );
  }
  return children;
}
