/**
 * Chart scaffolding shared by every Recharts figure: a sized container, an
 * HTML legend (so it never collides with the plot) and a themed tooltip.
 */
import type { ReactElement, ReactNode } from "react";
import { ResponsiveContainer } from "recharts";

export interface LegendItem {
  label: string;
  color: string;
  line?: boolean;
}

export function Chart(props: { height?: number; legend?: LegendItem[]; children: ReactElement }) {
  return (
    <div className="chart">
      {props.legend && <Legend items={props.legend} />}
      <div style={{ width: "100%", height: props.height ?? 280 }}>
        <ResponsiveContainer width="100%" height="100%">
          {props.children}
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function Legend({ items }: { items: LegendItem[] }) {
  return (
    <div className="legend">
      {items.map((item) => (
        <span key={item.label}>
          <span className={`swatch ${item.line ? "line" : ""}`} style={{ background: item.color }} />
          {item.label}
        </span>
      ))}
    </div>
  );
}

/** Tooltip body: a title line plus "label  value" rows. */
export function TooltipBox(props: { title?: ReactNode; rows: [string, ReactNode][] }) {
  return (
    <div className="tooltip">
      {props.title && <div className="tooltip-title">{props.title}</div>}
      {props.rows.map(([label, value]) => (
        <div className="tooltip-row" key={label}>
          <span>{label}</span>
          <strong>{value}</strong>
        </div>
      ))}
    </div>
  );
}

/**
 * Build a Recharts `content` renderer from a function of the hovered datum.
 * Keeps per-chart tooltip code to a single expression.
 */
export function tooltipFor<T>(render: (datum: T) => ReactNode) {
  return function TooltipContent(props: { active?: boolean; payload?: ReadonlyArray<{ payload?: unknown }> }) {
    const datum = props.payload?.[0]?.payload as T | undefined;
    if (!props.active || datum === undefined) return null;
    return <>{render(datum)}</>;
  };
}

export const barCursor = { fill: "rgba(20, 24, 31, 0.04)" };
