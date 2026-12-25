// SPDX-License-Identifier: AGPL-3.0-only

import { DownloadOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import { importService } from "./service";
import type { TImport, TImportProblem } from "./service";

/** The problems by row, and all of them as a file to work through beside the first one. */
export function ProblemTable({ projectId, found }: { projectId: string; found: TImport }) {
  const { t } = useTranslation();
  const { id, problems, problem_count } = found;
  if (!problems.length) return null;
  const keyed = problems.map((problem, index) => ({ ...problem, key: String(index) }));
  return (
    <section className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-body-sm-medium text-primary">{t("pz-imports:problems.title", { count: problem_count })}</h3>
        <a
          href={importService.problems(projectId, id)}
          download
          className="flex items-center gap-1.5 text-body-xs-medium text-link-primary hover:underline"
        >
          <DownloadOutline aria-hidden="true" className="size-4" />
          {t("pz-imports:problems.download")}
        </a>
      </div>
      <div className="flex max-h-64 min-h-0 flex-col">
        <DataTable<TImportProblem & { key: string }>
          columns={[
            {
              key: "row",
              content: t("pz-imports:problems.row"),
              tdRender: ({ row }) => <span className="tabular-nums">{row}</span>,
            },
            { key: "column", content: t("pz-imports:problems.column"), tdRender: ({ column }) => <bdi>{column}</bdi> },
            { key: "value", content: t("pz-imports:problems.value"), tdRender: ({ value }) => <bdi>{value}</bdi> },
            {
              key: "message",
              content: t("pz-imports:problems.problem"),
              tdRender: ({ message, is_warning }) => (
                <span className={is_warning ? "text-secondary" : "text-danger-primary"}>
                  {is_warning ? t("pz-imports:problems.warning", { message }) : message}
                </span>
              ),
            },
          ]}
          data={keyed}
          keyExtractor={({ key }) => key}
        />
      </div>
      {problem_count > problems.length && (
        <p className="text-body-xs-regular text-tertiary">
          {t("pz-imports:problems.more", { shown: problems.length, count: problem_count })}
        </p>
      )}
    </section>
  );
}
