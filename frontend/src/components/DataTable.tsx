/**
 * A plain, accessible table with typed column definitions.
 *
 *   <DataTable rows={data} columns={[
 *     { key: "name", header: "Model" },
 *     { key: "score", header: "Score", numeric: true, render: (r) => r.score.toFixed(3) },
 *   ]} />
 */
import type { ReactNode } from "react";

export interface Column<T> {
  key: string;
  header: string;
  numeric?: boolean;
  width?: number | string;
  render?: (row: T) => ReactNode;
}

export function DataTable<T>(props: {
  rows: T[];
  columns: Column<T>[];
  rowKey?: (row: T, index: number) => string | number;
  highlight?: (row: T) => boolean;
  maxHeight?: boolean;
}) {
  return (
    <div className={`table-wrap ${props.maxHeight ? "scroll" : ""}`}>
      <table>
        <thead>
          <tr>
            {props.columns.map((c) => (
              <th key={c.key} className={c.numeric ? "num" : undefined} style={{ width: c.width }}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {props.rows.map((row, i) => (
            <tr key={props.rowKey ? props.rowKey(row, i) : i} className={props.highlight?.(row) ? "highlight" : undefined}>
              {props.columns.map((c) => (
                <td key={c.key} className={c.numeric ? "num" : undefined}>
                  {c.render ? c.render(row) : String((row as Record<string, unknown>)[c.key] ?? "")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Inline progress bar for 0-1 values inside a table cell. */
export function BarCell({ value, color, label }: { value: number; color?: string; label?: string }) {
  return (
    <div className="bar-cell">
      <div className="track">
        <div className="fill" style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%`, background: color }} />
      </div>
      <span className="val">{label ?? `${(value * 100).toFixed(0)}%`}</span>
    </div>
  );
}
