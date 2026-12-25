// SPDX-License-Identifier: AGPL-3.0-only

import { useParams } from "react-router";
import Link from "next/link";
import useSWR from "swr";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import AnalyticsSectionWrapper from "@/components/analytics/analytics-section-wrapper";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { useUser } from "@/hooks/store/user";
import { requestHref } from "@/projectzero/components/requests/detail/which-item";
import { sinceText } from "@/projectzero/i18n/dates";
import { overviewService } from "@/projectzero/services/overview.service";
import type {
  TDepartmentRequestCounts,
  TRequestCounts,
  TRequestNumbers,
} from "@/projectzero/services/overview.service";

const LINK =
  "rounded-xs text-primary underline-offset-2 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong";

function useNumberColumns<T extends TRequestNumbers>(): DataTableColumn<T>[] {
  const { t } = useTranslation();
  return (["waiting", "open", "in_progress", "resolved", "older"] as const).map((key) => ({
    key,
    content: t(`pz-overview:requests.${key}`),
    tdRender: (row) => row[key],
  }));
}

/** Every type of the organization, with numbers only: no link leads from here to a request. */
export function RequestCountsByType({ rows }: { rows: TRequestCounts[] | undefined }) {
  const { t } = useTranslation();
  const numbers = useNumberColumns<TRequestCounts>();
  const columns: DataTableColumn<TRequestCounts>[] = [
    {
      key: "department",
      content: t("pz-overview:requests.department"),
      tdRender: ({ department }) => <bdi className="text-primary">{department}</bdi>,
    },
    { key: "type", content: t("pz-overview:requests.type"), tdRender: ({ type }) => <bdi>{type.label}</bdi> },
    ...numbers,
  ];
  if (rows?.length === 0)
    return (
      <EmptyStateCompact
        assetKey="work-item"
        title={t("pz-overview:requests.empty")}
        rootClassName="rounded-lg border border-subtle py-10"
      />
    );
  return <DataTable columns={columns} data={rows ?? []} keyExtractor={({ type }) => type.id} isLoading={!rows} />;
}

/** The departments whose requests the person reads. */
export const useReadRequests = (isShown: boolean) => {
  const { data: currentUser } = useUser();
  return useSWR(currentUser && isShown ? ["pz-requests-overview", currentUser.id] : null, overviewService.requestsIRead)
    .data;
};

export function RequestCountsByDepartment({ rows }: { rows: TDepartmentRequestCounts[] }) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const numbers = useNumberColumns<TDepartmentRequestCounts>();
  const columns: DataTableColumn<TDepartmentRequestCounts>[] = [
    {
      key: "department",
      content: t("pz-overview:requests.department"),
      tdRender: ({ code, label }) => (
        <Link href={`/${workspaceSlug}/departments/${code}/requests`} className={LINK}>
          <bdi>{label}</bdi>
        </Link>
      ),
    },
    ...numbers,
    {
      key: "late",
      content: t("pz-overview:requests.late"),
      tdRender: ({ late }) => <span className={late ? "text-danger-primary" : undefined}>{late}</span>,
    },
    {
      key: "longest",
      content: t("pz-overview:requests.longest"),
      tdRender: ({ longest }) =>
        longest ? (
          <span className="flex items-center gap-2 whitespace-nowrap">
            <Link href={requestHref(workspaceSlug, longest.number)} className={LINK}>
              <bdi>{longest.number}</bdi>
            </Link>
            <span className="text-tertiary">
              {t("pz-overview:requests.since", { since: sinceText(longest.since, currentLocale) })}
            </span>
          </span>
        ) : (
          <span className="text-tertiary">{t("common.none")}</span>
        ),
    },
  ];
  return (
    <AnalyticsSectionWrapper title={t("pz-overview:requests.title")}>
      <DataTable columns={columns} data={rows} keyExtractor={({ id }) => id} />
    </AnalyticsSectionWrapper>
  );
}
