import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En développement, Vite joue le rôle de passerelle API : chaque préfixe
// est redirigé vers son microservice. Les routes /internal/ ne sont jamais exposées.
const services = {
  "/api/auth": "http://127.0.0.1:8001",
  "/api/medications": "http://127.0.0.1:8002",
  "/api/equipment": "http://127.0.0.1:8003",
  "/api/requests": "http://127.0.0.1:8004",
  "/api/history": "http://127.0.0.1:8005",
  "/api/notifications": "http://127.0.0.1:8006",
};

// MEDSHARE_API_TARGET=http://localhost:8080 : frontend en développement branché sur
// les services conteneurisés (passerelle Nginx) au lieu des serveurs locaux.
const gateway = process.env.MEDSHARE_API_TARGET;

const proxy = Object.fromEntries(
  Object.entries(services).map(([prefix, target]) => [
    prefix,
    {
      target: gateway || target,
      changeOrigin: true,
      bypass: (req) => (req.url.includes("/internal/") ? false : undefined),
    },
  ])
);

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true, proxy },
});
