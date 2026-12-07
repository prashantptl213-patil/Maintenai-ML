/**
 * MaintenAI dashboard server (production).
 *
 *   npm run build   # compile the React app into dist/
 *   npm start       # serve it on http://localhost:3000
 *
 * Two jobs:
 *   1. Serve the static React build, falling back to index.html so client-side
 *      routes like /pipeline survive a page refresh.
 *   2. Proxy /api/* to the FastAPI model service, attaching the API key on the
 *      server side. The browser never sees the key.
 *
 * Environment:
 *   PORT      port to listen on            (default 3000)
 *   API_URL   FastAPI base URL             (default http://localhost:8000)
 *   API_KEY   shared key for the API       (optional)
 */
import express from "express";
import { createProxyMiddleware } from "http-proxy-middleware";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const PORT = Number(process.env.PORT ?? 3000);
const API_URL = process.env.API_URL ?? "http://localhost:8000";
const API_KEY = process.env.API_KEY ?? "";

const here = path.dirname(fileURLToPath(import.meta.url));
const dist = path.resolve(here, "..", "dist");

if (!existsSync(path.join(dist, "index.html"))) {
  console.error("No build found in frontend/dist - run `npm run build` first.");
  process.exit(1);
}

const app = express();
app.disable("x-powered-by");

// Liveness for container orchestration - the Node server itself, not the API.
app.get("/healthz", (_req, res) => res.json({ status: "ok" }));

app.use(
  "/api",
  createProxyMiddleware({
    target: API_URL,
    changeOrigin: true,
    proxyTimeout: 120_000,
    on: {
      proxyReq: (proxyReq) => {
        if (API_KEY) proxyReq.setHeader("X-API-Key", API_KEY);
      },
      error: (_err, _req, res) => {
        // The API is down or unreachable - answer with JSON the UI understands.
        if (!res.headersSent) {
          res.writeHead(502, { "Content-Type": "application/json" });
        }
        res.end(JSON.stringify({ detail: `Cannot reach the model API at ${API_URL}` }));
      },
    },
  }),
);

// Hashed assets can be cached for a long time; index.html must not be.
app.use(express.static(dist, { index: false, maxAge: "1y", immutable: true }));
app.get(/.*/, (_req, res) => {
  res.setHeader("Cache-Control", "no-cache");
  res.sendFile(path.join(dist, "index.html"));
});

app.listen(PORT, () => {
  console.log(`MaintenAI dashboard on http://localhost:${PORT}  (API -> ${API_URL}${API_KEY ? ", key set" : ""})`);
});
