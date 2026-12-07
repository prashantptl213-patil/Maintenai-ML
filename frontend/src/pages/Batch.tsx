/** Check a fleet - upload many readings and get a ranked list of machines to inspect. */
import { Download, FileSpreadsheet, Loader2, Shuffle, Upload } from "lucide-react";
import Papa from "papaparse";
import { useMemo, useRef, useState } from "react";

import { BarCell, DataTable } from "../components/DataTable";
import { Card, Notice, PageHeader, RiskBadge } from "../components/ui";
import { api } from "../lib/api";
import { int, pct } from "../lib/format";
import { RISK_ORDER, status } from "../lib/theme";
import type { Prediction, ProductType, Reading } from "../lib/types";

const REQUIRED: (keyof Reading)[] = ["type", "air", "process", "rpm", "torque", "wear"];
const MAX_ROWS = 1000;
const TEMPLATE = "type,air,process,rpm,torque,wear\nL,300,310,1500,40,120\nM,302.5,310.8,1310,55,200\n";

type Scored = Reading & Prediction & { id: number; cause: string };

// --------------------------------------------------------------------------- //
// Helpers
// --------------------------------------------------------------------------- //

/** Small seeded RNG (mulberry32) so the sample fleet is the same every time. */
function rng(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Plausible fleet snapshot with a handful of stressed machines mixed in. */
function sampleFleet(rows = 250): Reading[] {
  const random = rng(7);
  const normal = (mean: number, sd: number) =>
    mean + sd * Math.sqrt(-2 * Math.log(random() || 1e-9)) * Math.cos(2 * Math.PI * random());
  const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
  const round = (v: number, d = 1) => Math.round(v * 10 ** d) / 10 ** d;

  return Array.from({ length: rows }, (_, i) => {
    const air = normal(300, 2);
    const stressed = i % 12 === 5;
    const pick = random();
    const type: ProductType = pick < 0.5 ? "L" : pick < 0.8 ? "M" : "H";
    return {
      type,
      air: round(air),
      process: round(air + normal(10, 1)),
      rpm: Math.round(stressed ? 1200 + random() * 150 : clamp(normal(1540, 170), 1170, 2880)),
      torque: round(stressed ? 58 + random() * 14 : clamp(normal(40, 10), 4, 76)),
      wear: Math.floor(random() * 240),
    };
  });
}

function toCsv(rows: Scored[]): string {
  return Papa.unparse(
    rows.map((r) => ({
      machine: r.id,
      type: r.type,
      air: r.air,
      process: r.process,
      rpm: r.rpm,
      torque: r.torque,
      wear: r.wear,
      probability: r.probability.toFixed(5),
      risk_level: r.risk_level,
      alert: r.alert,
      likely_cause: r.cause,
      recommendation: r.recommendation,
    })),
  );
}

function download(filename: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  Object.assign(document.createElement("a"), { href: url, download: filename }).click();
  URL.revokeObjectURL(url);
}

/** Validate and convert parsed CSV rows; returns an error message or the readings. */
function toReadings(data: Record<string, string>[], columns: string[]): string | Reading[] {
  const missing = REQUIRED.filter((c) => !columns.includes(c));
  if (missing.length) return `The file is missing these columns: ${missing.join(", ")}.`;
  if (!data.length) return "The file has no rows.";
  if (data.length > MAX_ROWS) return `The file has ${int(data.length)} rows - the limit is ${int(MAX_ROWS)} per batch.`;

  const rows: Reading[] = [];
  for (const [i, r] of data.entries()) {
    const reading = {
      type: String(r.type).trim().toUpperCase() as ProductType,
      air: Number(r.air),
      process: Number(r.process),
      rpm: Number(r.rpm),
      torque: Number(r.torque),
      wear: Number(r.wear),
    };
    if (!["L", "M", "H"].includes(reading.type)) return `Row ${i + 1}: type must be L, M or H.`;
    const bad = REQUIRED.slice(1).find((k) => !Number.isFinite(reading[k as Exclude<keyof Reading, "type">]));
    if (bad) return `Row ${i + 1}: "${bad}" is not a number.`;
    rows.push(reading);
  }
  return rows;
}

// --------------------------------------------------------------------------- //
// Page
// --------------------------------------------------------------------------- //

export function BatchPage() {
  const [source, setSource] = useState("");
  const [scored, setScored] = useState<Scored[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  /** Load readings and score them straight away - one step for the user. */
  async function run(input: Reading[], label: string) {
    setSource(label);
    setScored(null);
    setError(null);
    setShowAll(false);
    setBusy(true);
    try {
      const results = await api.batch(input);
      const rows = input.map((reading, i) => {
        const r = results[i];
        const top = r.failure_modes.filter((m) => m.reliable).sort((a, b) => b.probability - a.probability)[0];
        const cause = r.alert && top && top.probability >= 0.2 ? top.name : "–";
        return { id: i + 1, ...reading, ...r, cause };
      });
      setScored(rows.sort((a, b) => b.probability - a.probability));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function parseFile(file: File) {
    Papa.parse<Record<string, string>>(file, {
      header: true,
      skipEmptyLines: true,
      transformHeader: (h) => h.trim().toLowerCase(),
      complete: (parsed) => {
        const result = toReadings(parsed.data, parsed.meta.fields ?? []);
        if (typeof result === "string") {
          setScored(null);
          setError(result);
        } else {
          void run(result, file.name);
        }
      },
      error: (err) => setError(`Could not read the file: ${err.message}`),
    });
  }

  const counts = useMemo(() => {
    if (!scored) return null;
    return Object.fromEntries(RISK_ORDER.map((l) => [l, scored.filter((r) => r.risk_level === l).length])) as Record<
      (typeof RISK_ORDER)[number],
      number
    >;
  }, [scored]);

  const flagged = scored?.filter((r) => r.alert) ?? [];
  const visible = showAll ? (scored ?? []) : flagged;

  return (
    <>
      <PageHeader title="Check a fleet">
        Upload a CSV with one row per machine. You'll get back a list of the machines to inspect first.
      </PageHeader>

      <div className="upload-row">
        <div
          className={`dropzone ${dragging ? "over" : ""}`}
          role="button"
          tabIndex={0}
          onClick={() => fileInput.current?.click()}
          onKeyDown={(e) => e.key === "Enter" && fileInput.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const file = e.dataTransfer.files[0];
            if (file) parseFile(file);
          }}
        >
          {busy ? <Loader2 size={26} className="spin" /> : <Upload size={26} />}
          <div>
            <strong>{busy ? "Checking machines…" : "Drop a CSV file here, or click to choose one"}</strong>
            <span>Columns: type, air, process, rpm, torque, wear · up to {int(MAX_ROWS)} rows</span>
          </div>
          <input
            ref={fileInput}
            type="file"
            accept=".csv,text/csv"
            hidden
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) parseFile(file);
              e.target.value = "";
            }}
          />
        </div>
        <div className="upload-side">
          <button className="btn" disabled={busy} onClick={() => void run(sampleFleet(), "a sample fleet of 250 machines")}>
            <Shuffle size={16} /> Try a sample fleet
          </button>
          <button className="btn ghost" onClick={() => download("maintenai_template.csv", TEMPLATE)}>
            <FileSpreadsheet size={16} /> Download template
          </button>
        </div>
      </div>

      {error && <Notice kind="error">{error}</Notice>}

      {scored && counts && (
        <>
          <Card title={`${int(scored.length)} machines checked`} subtitle={`From ${source}.`}>
            <div className="fleet-bar" role="img" aria-label="Machines by risk level">
              {RISK_ORDER.map((l) =>
                counts[l] ? (
                  <div key={l} style={{ flexGrow: counts[l], background: status[l].color }} title={`${status[l].label}: ${counts[l]}`} />
                ) : null,
              )}
            </div>
            <div className="fleet-counts">
              {RISK_ORDER.map((l) => (
                <div key={l}>
                  <RiskBadge level={l} />
                  <strong>{int(counts[l])}</strong>
                  <span>{pct(counts[l] / scored.length)}</span>
                </div>
              ))}
            </div>
          </Card>

          <Card
            title={showAll ? "All machines" : `${int(flagged.length)} machines need attention`}
            subtitle="Highest risk first - work from the top."
            action={
              <div className="card-actions">
                <button className="btn ghost small" onClick={() => setShowAll((v) => !v)}>
                  {showAll ? "Show only flagged" : "Show all"}
                </button>
                <button className="btn small" onClick={() => download("maintenai_results.csv", toCsv(scored))}>
                  <Download size={15} /> Export CSV
                </button>
              </div>
            }
          >
            {visible.length === 0 ? (
              <p className="muted">No machine crossed the alert threshold. 🎉</p>
            ) : (
              <DataTable
                rows={visible}
                rowKey={(r) => r.id}
                maxHeight
                columns={[
                  { key: "id", header: "Machine", render: (r) => <strong>#{r.id}</strong> },
                  { key: "risk", header: "Risk", render: (r) => <RiskBadge level={r.risk_level} /> },
                  {
                    key: "probability",
                    header: "Chance of failure",
                    width: 220,
                    render: (r) => <BarCell value={r.probability} color={status[r.risk_level].color} label={pct(r.probability, 1)} />,
                  },
                  { key: "cause", header: "Likely cause" },
                  {
                    key: "readings",
                    header: "Readings",
                    render: (r) => (
                      <span className="muted small">
                        {r.type} · {int(r.rpm)} rpm · {r.torque} Nm · {r.wear} min
                      </span>
                    ),
                  },
                ]}
              />
            )}
          </Card>
        </>
      )}
    </>
  );
}
