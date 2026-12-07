/**
 * Small presentational building blocks used on every page.
 * They hold no data logic - pass in what to show.
 */
import { AlertTriangle, ChevronRight, Info, Loader2, ServerCrash } from "lucide-react";
import type { ReactNode } from "react";

import { status as statusTokens } from "../lib/theme";
import type { RiskLevel } from "../lib/types";

// --------------------------------------------------------------------------- //
// Page structure
// --------------------------------------------------------------------------- //

/** Page title + one sentence of context. Optional actions sit on the right. */
export function PageHeader(props: { title: string; children?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="page-header">
      <div>
        <h1>{props.title}</h1>
        {props.children && <p>{props.children}</p>}
      </div>
      {props.actions && <div className="page-actions">{props.actions}</div>}
    </header>
  );
}

/** White panel with an optional title row. */
export function Card(props: {
  title?: ReactNode;
  subtitle?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${props.className ?? ""}`}>
      {(props.title || props.action) && (
        <div className="card-head">
          <div>
            {props.title && <h2>{props.title}</h2>}
            {props.subtitle && <p>{props.subtitle}</p>}
          </div>
          {props.action}
        </div>
      )}
      {props.children}
    </section>
  );
}

/** Collapsible "show me more" block - keeps pages calm by default. */
export function More(props: { label: string; children: ReactNode; open?: boolean }) {
  return (
    <details className="more" open={props.open}>
      <summary>
        <ChevronRight size={16} className="chev" />
        {props.label}
      </summary>
      <div className="more-body">{props.children}</div>
    </details>
  );
}

// --------------------------------------------------------------------------- //
// Numbers
// --------------------------------------------------------------------------- //

export interface StatItem {
  label: string;
  value: ReactNode;
  note?: ReactNode;
  tone?: string;
}

export function Stat({ label, value, note, tone }: StatItem) {
  return (
    <div className="stat">
      <div className="stat-label">{label}</div>
      <div className="stat-value" style={tone ? { color: tone } : undefined}>
        {value}
      </div>
      {note && <div className="stat-note">{note}</div>}
    </div>
  );
}

export function StatRow({ items }: { items: StatItem[] }) {
  return (
    <div className="stat-row" style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}>
      {items.map((item) => (
        <Stat key={item.label} {...item} />
      ))}
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Risk status - always colour + icon + words, never colour alone
// --------------------------------------------------------------------------- //

export function RiskBadge({ level, large }: { level: RiskLevel; large?: boolean }) {
  const s = statusTokens[level];
  return (
    <span className={`risk-badge ${large ? "large" : ""}`} style={{ color: s.ink, background: s.soft }}>
      <span aria-hidden style={{ color: s.color }}>
        {s.icon}
      </span>
      {s.label}
    </span>
  );
}

// --------------------------------------------------------------------------- //
// Feedback
// --------------------------------------------------------------------------- //

export function Notice(props: { kind?: "info" | "warn" | "error"; children: ReactNode }) {
  const kind = props.kind ?? "info";
  const Icon = kind === "info" ? Info : AlertTriangle;
  return (
    <div className={`notice ${kind}`} role={kind === "error" ? "alert" : "status"}>
      <Icon size={17} />
      <div>{props.children}</div>
    </div>
  );
}

export function ApiUnavailable({ error }: { error: string }) {
  return (
    <div className="empty">
      <ServerCrash size={30} />
      <h3>Can't load data from the model API</h3>
      <p>{error}</p>
      <p className="faint">
        Start it with <code>python -m uvicorn src.api.app:app --port 8000</code>, then refresh this page.
      </p>
    </div>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="loading">
      <Loader2 size={18} className="spin" />
      {label}
    </div>
  );
}

/** Numbered plain-language findings. */
export function KeyPoints({ items }: { items: string[] }) {
  return (
    <ol className="key-points">
      {items.map((text) => (
        <li key={text}>{text.replace(/\*(.+?)\*/g, "$1")}</li>
      ))}
    </ol>
  );
}
