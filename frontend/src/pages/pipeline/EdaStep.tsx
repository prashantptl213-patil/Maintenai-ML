/** Step 3 - exploratory data analysis: how rare failures are and when they happen. */
import { useState } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, LabelList, ReferenceLine, Tooltip, XAxis, YAxis } from "recharts";

import { Chart, TooltipBox, barCursor, tooltipFor } from "../../components/charts";
import { DataTable } from "../../components/DataTable";
import { Card, More, StatRow } from "../../components/ui";
import { int, pct } from "../../lib/format";
import { axisProps, color, gridProps } from "../../lib/theme";
import type { EdaStep as Step } from "../../lib/types";

const MODE_NAMES: Record<string, string> = {
  twf: "Tool wear",
  hdf: "Overheating",
  pwf: "Power",
  osf: "Overstrain",
  rnf: "Random",
};

export function EdaStep({ step }: { step: Step }) {
  const labels = Object.fromEntries(step.feature_stats.map((s) => [s.feature, s.label]));
  const sensors = Object.keys(step.risk_curves);
  const [sensor, setSensor] = useState(sensors.includes("torque_nm") ? "torque_nm" : sensors[0]);

  const overall = step.class_balance.failure_rate;
  const curve = step.risk_curves[sensor];
  const risk = curve.bucket_mid.map((x, i) => ({ x, rate: curve.failure_rate[i], rows: curve.rows[i] }));

  const modes = Object.entries(step.failure_modes)
    .map(([code, count]) => ({ name: MODE_NAMES[code] ?? code, value: count }))
    .sort((a, b) => b.value - a.value);
  const riskiest = [...step.failure_rate_by_type].sort((a, b) => b.failure_rate - a.failure_rate)[0];

  return (
    <>
      <StatRow
        items={[
          {
            label: "Readings that failed",
            value: pct(overall, 1),
            note: `${int(step.class_balance.failure)} of ${int(step.class_balance.normal + step.class_balance.failure)} - about 1 in ${Math.round(1 / overall)}`,
          },
          { label: "Most common failure", value: modes[0].name, note: `${modes[0].value} cases` },
          { label: "Riskiest product grade", value: riskiest.label.replace(/\s*\(.*\)/, ""), note: `${pct(riskiest.failure_rate, 1)} fail` },
        ]}
      />

      <Card
        title="When do machines fail?"
        subtitle="Failure rate across the range of each sensor. The grey line is the overall average."
        action={
          <div className="segmented small" role="radiogroup" aria-label="Sensor">
            {sensors.map((s) => (
              <button key={s} role="radio" aria-checked={s === sensor} onClick={() => setSensor(s)}>
                {(labels[s] ?? s).replace(/\s*\(.*\)/, "")}
              </button>
            ))}
          </div>
        }
      >
        <Chart height={280}>
          <AreaChart data={risk} margin={{ left: 0, right: 16, top: 12, bottom: 12 }}>
            <defs>
              <linearGradient id="riskFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor={color.orange} stopOpacity={0.25} />
                <stop offset="1" stopColor={color.orange} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid {...gridProps} />
            <XAxis
              dataKey="x"
              type="number"
              domain={["dataMin", "dataMax"]}
              {...axisProps}
              axisLine={{ stroke: color.axis }}
              tickFormatter={(v) => Number(v).toFixed(0)}
              label={{ value: labels[sensor] ?? sensor, position: "insideBottom", offset: -2, fill: color.inkMuted, fontSize: 12 }}
              height={40}
            />
            <YAxis {...axisProps} axisLine={false} tickFormatter={(v) => pct(v)} width={44} />
            <ReferenceLine y={overall} stroke={color.greyDark} strokeDasharray="4 4" />
            <Tooltip
              cursor={{ stroke: color.axis }}
              content={tooltipFor<(typeof risk)[number]>((d) => (
                <TooltipBox
                  title={`${labels[sensor] ?? sensor} ≈ ${d.x.toFixed(1)}`}
                  rows={[
                    ["Failure rate", pct(d.rate, 1)],
                    ["Readings", int(d.rows)],
                  ]}
                />
              ))}
            />
            <Area type="monotone" dataKey="rate" stroke={color.orange} strokeWidth={2} fill="url(#riskFill)" dot={false} activeDot={{ r: 4 }} />
          </AreaChart>
        </Chart>
        <p className="footnote">
          Try <strong>Torque</strong> and <strong>Rotational speed</strong>: risk climbs at both ends, a U-shape that a
          straight-line model can't capture on its own.
        </p>
      </Card>

      <Card title="Types of failure" subtitle="How many failures of each kind are in the data.">
        <Chart height={210}>
          <BarChart data={modes} layout="vertical" margin={{ left: 0, right: 40, top: 0, bottom: 0 }}>
            <XAxis type="number" hide />
            <YAxis type="category" dataKey="name" width={100} {...axisProps} axisLine={false} />
            <Tooltip cursor={barCursor} content={tooltipFor<(typeof modes)[number]>((d) => <TooltipBox title={d.name} rows={[["Failures", d.value]]} />)} />
            <Bar dataKey="value" fill={color.blue} radius={[0, 4, 4, 0]} barSize={18}>
              <LabelList dataKey="value" position="right" fill={color.ink} fontSize={12} fontWeight={600} />
            </Bar>
          </BarChart>
        </Chart>
      </Card>

      <More label="Failure rate by product grade">
        <DataTable
          rows={step.failure_rate_by_type}
          rowKey={(r) => r.type}
          columns={[
            { key: "label", header: "Grade", render: (r) => <strong>{r.label}</strong> },
            { key: "rows", header: "Readings", numeric: true, render: (r) => int(r.rows) },
            { key: "failures", header: "Failures", numeric: true, render: (r) => int(r.failures) },
            { key: "rate", header: "Failure rate", numeric: true, render: (r) => pct(r.failure_rate, 1) },
          ]}
        />
      </More>
    </>
  );
}
