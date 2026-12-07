/** Step 1 - data collection: where the data comes from and what each column means. */
import { ExternalLink } from "lucide-react";

import { DataTable } from "../../components/DataTable";
import { Card, More, StatRow } from "../../components/ui";
import { int } from "../../lib/format";
import type { CollectionStep as Step } from "../../lib/types";

const ROLE_TEXT: Record<Step["data_dictionary"][number]["role"], string> = {
  feature: "Model input",
  target: "What we predict",
  identifier: "ID - dropped",
  leakage: "Leaks the answer - dropped",
  unused: "Not used",
};

export function CollectionStep({ step }: { step: Step }) {
  const inputs = step.data_dictionary.filter((c) => c.role === "feature").length;

  return (
    <>
      <StatRow
        items={[
          { label: "Machine readings", value: int(step.rows) },
          { label: "Columns", value: step.columns, note: `${inputs} used as model inputs` },
          { label: "File size", value: `${int(step.file.size_kb)} KB`, note: "checksum recorded" },
        ]}
      />

      <Card title="The columns" subtitle="Every column is tagged so nothing that gives away the answer slips into the model.">
        <DataTable
          rows={step.data_dictionary}
          rowKey={(r) => r.column}
          columns={[
            { key: "column", header: "Column", render: (r) => <strong>{r.column}</strong> },
            { key: "role", header: "Used as", render: (r) => <span className={`role ${r.role}`}>{ROLE_TEXT[r.role]}</span> },
            { key: "description", header: "Meaning", render: (r) => <span className="muted">{r.description}</span> },
          ]}
        />
      </Card>

      <More label="About the source">
        <dl className="facts">
          <dt>Dataset</dt>
          <dd>{step.source.name}</dd>
          <dt>Publisher</dt>
          <dd>{step.source.publisher}</dd>
          <dt>Nature</dt>
          <dd>{step.source.nature}</dd>
          <dt>Licence</dt>
          <dd>{step.source.licence}</dd>
          <dt>SHA-256</dt>
          <dd>
            <code className="wrap">{step.file.sha256}</code>
          </dd>
          <dt>Link</dt>
          <dd>
            <a href={step.source.url} target="_blank" rel="noreferrer" className="link">
              UCI repository <ExternalLink size={13} />
            </a>
          </dd>
        </dl>
      </More>
    </>
  );
}
