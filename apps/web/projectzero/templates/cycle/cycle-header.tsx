// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import type { TCycleDraft, TPayload, TRuleAsk } from "@/projectzero/services/template.service";
import { anchorsOf } from "../dates/anchors";
import { DateRuleControl } from "../dates/date-rule-control";
import { VariableText } from "../editor/variable-text";

type Props = {
  doc: TPayload;
  cycle?: TCycleDraft;
  change: (edit: (now: TPayload) => TPayload) => void;
  onNew: () => void;
  readOnly: boolean;
  sample?: TRuleAsk["sample"];
};

export function CycleHeader({ doc, cycle = doc.cycles?.[0], change, onNew, readOnly, sample }: Props) {
  const { t, currentLocale } = useTranslation();
  if (!cycle) return null;
  const set = (edit: Partial<TCycleDraft>) =>
    change((now) => ({
      ...now,
      cycles: now.cycles?.map((row) => (row.n === cycle.n ? { ...row, ...edit } : row)),
    }));
  const anchors = anchorsOf(doc, undefined, currentLocale);
  const nameLabel = t("pz-templates:editor.cycle_name");
  return (
    <section
      aria-label={t("pz-templates:kind.cycle")}
      className="@container flex min-w-0 flex-col gap-3 rounded-lg border border-subtle bg-layer-1 p-3"
    >
      <div>
        <div className="mb-1 text-body-sm-medium text-primary">{nameLabel}</div>
        <div className="rounded-md border border-subtle bg-surface-1">
          <VariableText
            id={doc.kind === "cycle" ? "pz-cycle-name" : "pz-cycle-name-" + cycle.n}
            label={nameLabel}
            variables={doc.variables}
            readOnly={readOnly}
            value={cycle.name ?? ""}
            onChange={(name) => set({ name })}
            onNew={onNew}
          />
        </div>
      </div>
      <TextAreaField
        label={t("pz-templates:editor.cycle_description")}
        value={cycle.description ?? ""}
        maxLength={5000}
        dir="auto"
        size="lg"
        readOnly={readOnly}
        onChange={(event) => set({ description: event.target.value })}
      />
      <div className="grid min-w-0 grid-cols-1 gap-2 @[620px]:grid-cols-2">
        {(["start", "end"] as const).map((part) => (
          <DateRuleControl
            key={part}
            doc={doc}
            sample={sample}
            disabled={readOnly}
            label={t("pz-templates:editor.date_rule.cycle_" + part)}
            anchors={anchors.filter(({ value }) => value !== "{{cycle" + cycle.n + "." + part + "}}")}
            value={cycle[part] ?? ""}
            onChange={(next) => set({ [part]: next || null })}
          />
        ))}
      </div>
    </section>
  );
}
