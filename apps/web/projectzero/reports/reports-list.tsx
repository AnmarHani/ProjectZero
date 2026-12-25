// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import { KindDrawing } from "./kind-drawing";
import { KINDS } from "./options";
import { ReportsTable } from "./reports-table";
import { useProjectReports } from "./use-reports";

/** The PDF reports of one project. Without any, whoever may make one sees the two kinds. */
export function ReportsList({ projectId, workspaceSlug }: { projectId: string; workspaceSlug: string }) {
  const { t } = useTranslation();
  const { data, error, mutate } = useProjectReports(projectId);
  if (error?.code === "not_found") return <NotFound />;
  if (error && !data) return <CouldNotLoad title={t("pz-reports:could_not_load")} retry={mutate} />;
  if (!data)
    return (
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="40px" />
        <Loader.Item height="40px" />
        <Loader.Item height="40px" />
      </Loader>
    );
  if (data.results.length > 0) return <ReportsTable reports={data.results} workspaceSlug={workspaceSlug} />;
  if (!data.can.includes("create"))
    return <p className="py-12 text-center text-body-sm-regular text-secondary">{t("pz-reports:empty.reader")}</p>;
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-8 py-8">
      <div className="flex flex-col gap-2 text-center">
        <h2 className="text-h4-medium text-primary">{t("pz-reports:empty.title")}</h2>
        <p className="text-body-sm-regular text-secondary">{t("pz-reports:empty.maker")}</p>
      </div>
      <ul className="grid gap-4 md:grid-cols-2">
        {KINDS.map((kind) => (
          <li
            key={kind}
            className="relative flex items-center gap-5 rounded-xl border border-subtle bg-surface-1 p-5 transition-colors focus-within:ring-2 focus-within:ring-accent-strong hover:border-strong"
          >
            <KindDrawing kind={kind} />
            <div className="flex min-w-0 flex-col gap-1">
              <h3 className="text-h6-medium text-primary">
                <Link
                  href={`/${workspaceSlug}/projects/${projectId}/reports/new?kind=${kind}`}
                  className="outline-none after:absolute after:inset-0"
                >
                  {t(`pz-reports:kind.${kind}.name`)}
                </Link>
              </h3>
              <p className="text-body-sm-regular text-secondary">{t(`pz-reports:kind.${kind}.about`)}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
