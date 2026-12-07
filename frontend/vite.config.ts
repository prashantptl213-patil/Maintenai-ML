/**
 * Vite config for local development.
 *
 * `npm run dev` serves the React app with hot reload on :5173 and forwards
 * every /api/* call to the FastAPI service - the same contract the
 * production Node server (server/index.mjs) implements. The API key is added
 * here, on the dev server, so it never ships to the browser.
 */
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), ""), ...process.env };
  const apiUrl = env.API_URL ?? "http://localhost:8000";
  const apiKey = env.API_KEY ?? "";

  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        "/api": {
          target: apiUrl,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api/, ""),
          headers: apiKey ? { "X-API-Key": apiKey } : {},
        },
      },
    },
    build: {
      outDir: "dist",
      chunkSizeWarningLimit: 1200,
    },
  };
});
