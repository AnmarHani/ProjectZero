// SPDX-License-Identifier: AGPL-3.0-only

import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import { ProblemTable } from "./problem-table";
import type { TImportReview } from "./service";

type Props = {
  projectId: string;
  review: TImportReview;
  leavesOut: boolean;
  onLeavesOut: (leavesOut: boolean) => void;
  automations: boolean;
  onAutomations: (automations: boolean) => void;
};

/** The third step: the first rows as they will look, and what is wrong with the file. */
export function CheckStep({ projectId, review, leavesOut, onLeavesOut, automations, onAutomations }: Props) {
  const { t } = useTranslation();
  const { columns, fields, preview, row_counts: rows } = review;
  const label = (column: number) => fields.find(({ key }) => key === columns[column].field)?.label ?? "";
  const without = rows.all - rows.ready;
  return (
    <div className="flex flex-col gap-6">
      <p role="status" className="text-body-sm-medium text-primary">
        {t("pz-imports:check.ready", { ready: rows.ready, all: rows.all })}
      </p>
      <ProblemTable projectId={projectId} found={review} />
      {preview.rows.length > 0 && (
        <section className="flex flex-col gap-2">
          <h3 className="text-body-sm-medium text-primary">
            {t("pz-imports:check.preview", { count: preview.rows.length })}
          </h3>
          <div className="flex max-h-72 min-h-0 flex-col">
            <DataTable<TImportReview["preview"]["rows"][number]>
              columns={[
                {
                  key: "row",
                  content: t("pz-imports:problems.row"),
                  tdRender: ({ row }) => <span className="text-tertiary tabular-nums">{row}</span>,
                },
                ...preview.columns.map((column, index) => ({
                  key: String(column),
                  content: label(column),
                  tdRender: ({ cells, wrong_columns }: TImportReview["preview"]["rows"][number]) =>
                    wrong_columns.includes(column) ? (
                      <span className="text-danger-primary">
                        <bdi>{cells[index] || "?"}</bdi>
                        <span className="sr-only"> {t("pz-imports:check.wrong")}</span>
                      </span>
                    ) : (
                      <bdi>{cells[index]}</bdi>
                    ),
                })),
              ]}
              data={preview.rows}
              keyExtractor={({ row }) => String(row)}
            />
          </div>
        </section>
      )}
      <div className="flex flex-col gap-3">
        {without > 0 && rows.ready > 0 && (
          <CheckboxField
            size="lg"
            label={t("pz-imports:check.leave_out", { count: without })}
            hint={t("pz-imports:check.leave_out_about")}
            checked={leavesOut}
            onCheckedChange={(checked) => onLeavesOut(checked)}
          />
        )}
        <CheckboxField
          size="lg"
          label={t("pz-imports:check.automations")}
          hint={t("pz-imports:check.automations_about")}
          checked={automations}
          onCheckedChange={(checked) => onAutomations(checked)}
        />
      </div>
    </div>
  );
}
