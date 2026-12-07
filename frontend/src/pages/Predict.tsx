/** Check a machine - enter readings, get a risk level, the reasons and the likely cause. */
import { Gauge, Loader2 } from "lucide-react";
import { useState, type CSSProperties } from "react";

import { Card, Notice, PageHeader, RiskBadge } from "../components/ui";
import { api } from "../lib/api";
import { int, pct, readable } from "../lib/format";
import { RISK_ORDER, color, status } from "../lib/theme";
import type { Prediction, ProductType, Reading, RiskLevel } from "../lib/types";

// Ready-made scenarios; each one pushes a different failure mechanism.
const PRESETS: Record<string, Reading> = {
  Healthy: { type: "M", air: 300.0, process: 310.0, rpm: 1500, torque: 40.0, wear: 60 },
  "Overheating": { type: "L", air: 302.8, process: 310.9, rpm: 1320, torque: 52.0, wear: 90 },
  "Power overload": { type: "L", air: 299.0, process: 309.5, rpm: 1250, torque: 72.0, wear: 40 },
  Overstrain: { type: "L", air: 300.5, process: 310.5, rpm: 1380, torque: 58.0, wear: 215 },
  "Worn tool": { type: "M", air: 300.0, process: 310.0, rpm: 1550, torque: 38.0, wear: 225 },
};

type NumericField = Exclude<keyof Reading, "type">;

const SLIDERS: { field: NumericField; label: string; unit: string; min: number; max: number; step: number; digits: number }[] = [
  { field: "air", label: "Air temperature", unit: "K", min: 290, max: 310, step: 0.1, digits: 1 },
  { field: "process", label: "Process temperature", unit: "K", min: 300, max: 320, step: 0.1, digits: 1 },
  { field: "rpm", label: "Rotational speed", unit: "rpm", min: 1000, max: 3000, step: 10, digits: 0 },
  { field: "torque", label: "Torque", unit: "Nm", min: 0, max: 80, step: 0.5, digits: 1 },
  { field: "wear", label: "Tool wear", unit: "min", min: 0, max: 260, step: 1, digits: 0 },
];

const TYPES: { value: ProductType; label: string }[] = [
  { value: "L", label: "Low" },
  { value: "M", label: "Medium" },
  { value: "H", label: "High" },
];

export function PredictPage() {
  const [preset, setPreset] = useState<string | null>(null);
  const [reading, setReading] = useState<Reading>(PRESETS.Healthy);
  const [result, setResult] = useState<{ reading: Reading; prediction: Prediction } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function analyse(input: Reading) {
    setBusy(true);
    setError(null);
    try {
      const prediction = await api.predict(input);
      setResult({ reading: input, prediction });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function update<K extends keyof Reading>(key: K, value: Reading[K]) {
    setReading((r) => ({ ...r, [key]: value }));
    setPreset(null);
  }

  function choosePreset(name: string) {
    setPreset(name);
    setReading(PRESETS[name]);
    void analyse(PRESETS[name]); // one click = instant answer
  }

  const stale = result !== null && JSON.stringify(result.reading) !== JSON.stringify(reading);
  const power = (reading.torque * reading.rpm * 2 * Math.PI) / 60;

  return (
    <>
      <PageHeader title="Check a machine">
        Enter its current readings, or pick a scenario, to see how likely it is to fail and why.
      </PageHeader>

      <div className="predict-layout">
        <Card title="Machine readings">
          <div className="field-label">Try a scenario</div>
          <div className="chips">
            {Object.keys(PRESETS).map((name) => (
              <button key={name} className="chip" aria-pressed={preset === name} onClick={() => choosePreset(name)}>
                {name}
              </button>
            ))}
          </div>

          <form
            className="form"
            onSubmit={(e) => {
              e.preventDefault();
              void analyse(reading);
            }}
          >
            <div>
              <div className="field-label">Product quality</div>
              <div className="segmented" role="radiogroup" aria-label="Product quality">
                {TYPES.map((t) => (
                  <button
                    type="button"
                    role="radio"
                    key={t.value}
                    aria-checked={reading.type === t.value}
                    onClick={() => update("type", t.value)}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </div>

            {SLIDERS.map((s) => (
              <Slider key={s.field} {...s} value={reading[s.field]} onChange={(v) => update(s.field, v)} />
            ))}

            <div className="derived">
              <span>
                Temp. gap <strong>{(reading.process - reading.air).toFixed(1)} K</strong>
              </span>
              <span>
                Power <strong>{(power / 1000).toFixed(1)} kW</strong>
              </span>
              <span>
                Strain <strong>{int(reading.torque * reading.wear)}</strong>
              </span>
            </div>

            <button className="btn primary block" type="submit" disabled={busy}>
              {busy ? <Loader2 size={16} className="spin" /> : <Gauge size={16} />}
              {busy ? "Checking…" : "Check risk"}
            </button>
          </form>
        </Card>

        <div className="result-col">
          {error && <Notice kind="error">{error}</Notice>}
          {stale && <Notice kind="warn">Readings changed - press Check risk to update the result.</Notice>}
          {result ? (
            <Result prediction={result.prediction} faded={stale} />
          ) : (
            !error && (
              <div className="card empty">
                <Gauge size={34} />
                <h3>No result yet</h3>
                <p>Pick a scenario on the left, or set the readings and press Check risk.</p>
              </div>
            )
          )}
        </div>
      </div>
    </>
  );
}

// --------------------------------------------------------------------------- //
// Inputs
// --------------------------------------------------------------------------- //

function Slider(props: {
  label: string;
  unit: string;
  min: number;
  max: number;
  step: number;
  digits: number;
  value: number;
  onChange: (value: number) => void;
}) {
  const fill = ((props.value - props.min) / (props.max - props.min)) * 100;
  return (
    <label className="slider">
      <div className="slider-head">
        <span>{props.label}</span>
        <output>
          {props.value.toFixed(props.digits)} <small>{props.unit}</small>
        </output>
      </div>
      <input
        type="range"
        min={props.min}
        max={props.max}
        step={props.step}
        value={props.value}
        onChange={(e) => props.onChange(Number(e.target.value))}
        style={{ "--fill": `${fill}%` } as CSSProperties}
      />
    </label>
  );
}

// --------------------------------------------------------------------------- //
// Result
// --------------------------------------------------------------------------- //

function Result({ prediction, faded }: { prediction: Prediction; faded: boolean }) {
  const { probability, threshold, risk_level: level } = prediction;

  // Keep only the reasons that actually move the needle (> 1 percentage point).
  const reasons = [...(prediction.drivers ?? [])]
    .filter((d) => Math.abs(d.probability_change) >= 0.01)
    .sort((a, b) => Math.abs(b.probability_change) - Math.abs(a.probability_change))
    .slice(0, 3);
  const biggest = Math.max(0.01, ...reasons.map((d) => Math.abs(d.probability_change)));

  const causes = prediction.failure_modes
    .filter((m) => m.reliable && m.probability >= 0.2)
    .sort((a, b) => b.probability - a.probability)
    .slice(0, 2);

  return (
    <div className="card result" style={{ opacity: faded ? 0.55 : 1 }}>
      <div className="result-head">
        <RiskBadge level={level} large />
        <div className="result-number">
          {pct(probability, 1)}
          <span>chance of failure</span>
        </div>
        <p className="result-advice">{prediction.recommendation}</p>
      </div>

      <RiskMeter probability={probability} threshold={threshold} level={level} />

      {prediction.out_of_range.length > 0 && (
        <Notice kind="warn">
          Unusual reading: {prediction.out_of_range.join(", ")} is outside what the model was trained on, so treat this
          result with care.
        </Notice>
      )}

      <div className="result-section">
        <h3>Main reasons</h3>
        {reasons.length === 0 ? (
          <p className="muted">All readings are close to normal - nothing stands out.</p>
        ) : (
          <ul className="reasons">
            {reasons.map((d) => {
              const up = d.probability_change > 0;
              return (
                <li key={d.feature}>
                  <div className="reason-text">
                    <strong>{d.label}</strong>
                    <span>
                      {readable(d.value)} (normal is about {readable(d.reference)})
                    </span>
                  </div>
                  <div className="reason-bar">
                    <div
                      style={{
                        width: `${(Math.abs(d.probability_change) / biggest) * 100}%`,
                        background: up ? color.orange : color.blue,
                      }}
                    />
                  </div>
                  <span className="reason-value" style={{ color: up ? "#c2511a" : color.blue }}>
                    {up ? "+" : "−"}
                    {Math.abs(d.probability_change * 100).toFixed(0)} pts
                  </span>
                </li>
              );
            })}
          </ul>
        )}
        {reasons.length > 0 && <p className="footnote">How much the risk would drop if this reading went back to normal.</p>}
      </div>

      <div className="result-section">
        <h3>Most likely cause</h3>
        {causes.length === 0 ? (
          <p className="muted">No specific failure type stands out.</p>
        ) : (
          <ul className="causes">
            {causes.map((m) => (
              <li key={m.code}>
                <span>{m.name}</span>
                <strong>{pct(m.probability)}</strong>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

/**
 * Four equal segments, one per risk level, with a marker for this machine.
 *
 * The bands are not equally wide in probability (the alert threshold is well
 * under 1%), so each segment is drawn the same width and the marker is placed
 * inside its own segment on a log scale. Easy to read, still honest.
 */
function RiskMeter({ probability, threshold, level }: { probability: number; threshold: number; level: RiskLevel }) {
  const levels: RiskLevel[] = [...RISK_ORDER].reverse(); // low -> critical
  const edges = [0.001, threshold, 0.25, 0.6, 1];
  const index = levels.indexOf(level);
  const lo = Math.log10(edges[index]);
  const hi = Math.log10(edges[index + 1]);
  const within = Math.min(1, Math.max(0, (Math.log10(Math.max(probability, 0.001)) - lo) / (hi - lo)));
  const left = ((index + within) / levels.length) * 100;

  return (
    <div className="meter" role="img" aria-label={`${status[level].label}: ${pct(probability, 1)} chance of failure`}>
      <div className="meter-track">
        {levels.map((l) => (
          <div key={l} className={`meter-seg ${l === level ? "on" : ""}`} style={{ background: status[l].color }} />
        ))}
        <div className="meter-marker" style={{ left: `${left}%` }} />
      </div>
      <div className="meter-labels">
        {levels.map((l, i) => (
          <span key={l} className={l === level ? "on" : ""}>
            {status[l].label}
            <small>{i === 0 ? `under ${pct(threshold, 1)}` : i === 3 ? "over 60%" : `${pct(edges[i], i === 1 ? 1 : 0)}–${pct(edges[i + 1])}`}</small>
          </span>
        ))}
      </div>
    </div>
  );
}
