// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { Badge } from "@makeplane/propel/components/badge";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from "@makeplane/propel/components/menu";
import {
  DeleteOutline,
  DownloadOutline,
  MoreHorizontalOutline,
  NewTabArrowOutline,
  RefreshOutline,
} from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { API_BASE_URL } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { reportsService } from "@/projectzero/services/reports.service";
import type { TReport } from "@/projectzero/services/reports.service";
import { refreshReports } from "./use-reports";

type Props = {
  reports: TReport[];
  workspaceSlug: string;
  /** On the page of a client, the column names the project instead of the client. */
  projects?: { id: string; name: string }[];
};

const address = (report: TReport, isOpened: boolean) => `${API_BASE_URL}${report.file_url}${isOpened ? "?open=1" : ""}`;

/** PDF reports with what can be done with each. */
export function ReportsTable({ reports, workspaceSlug, projects }: Props) {
  const { t } = useTranslation();
  const [deleting, setDeleting] = useState<TReport | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const act = async (step: () => Promise<unknown>, done: string) => {
    setIsBusy(true);
    try {
      await step();
      await refreshReports();
      setToast({ type: "success", title: done });
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("pz-reports:not_changed"),
        message: (refusal as TPzError).message || t("pz-common:try_again"),
      });
    }
    setIsBusy(false);
    setDeleting(null);
  };

  const columns: DataTableColumn<TReport>[] = [
    {
      key: "title",
      content: t("pz-reports:column.report"),
      tdRender: (report) => (
        <div className="flex min-w-56 flex-col gap-0.5 py-1">
          <span className="flex min-w-0 items-center gap-2">
            {report.file_url ? (
              <a
                href={address(report, true)}
                target="_blank"
                rel="noreferrer"
                className="truncate text-body-sm-medium text-primary hover:underline"
              >
                <bdi>{report.title}</bdi>
              </a>
            ) : (
              <bdi className="truncate text-body-sm-medium text-secondary">{report.title}</bdi>
            )}
            {report.state === "waiting" && <Badge variant="info" size="sm" label={t("pz-reports:state.waiting")} />}
            {report.state === "failed" && <Badge variant="danger" size="sm" label={t("pz-reports:state.failed")} />}
          </span>
          <span className="text-body-xs-regular text-tertiary">{t(`pz-reports:kind.${report.kind}.name`)}</span>
        </div>
      ),
    },
    {
      key: "about",
      content: t(projects ? "pz-reports:column.project" : "pz-reports:column.client"),
      tdRender: (report) => {
        const about = projects ? projects.find(({ id }) => id === report.project_id) : report.client;
        if (!about) return <span className="text-tertiary">{t("pz-reports:no_client")}</span>;
        const path = projects ? `projects/${about.id}/reports` : `clients/${about.id}`;
        return (
          <Link href={`/${workspaceSlug}/${path}`} className="truncate text-secondary hover:underline">
            <bdi>{about.name}</bdi>
          </Link>
        );
      },
    },
    {
      key: "made",
      content: t("pz-reports:column.made"),
      tdRender: (report) => (
        <span className="flex flex-col text-secondary">
          <time dateTime={report.made_at}>{dateAndTime(report.made_at)}</time>
          {report.made_by && <bdi className="text-body-xs-regular text-tertiary">{report.made_by}</bdi>}
        </span>
      ),
    },
    {
      key: "actions",
      content: "",
      tdRender: (report) => (
        <div className="flex justify-end gap-1">
          {report.file_url && (
            <IconButton
              variant="ghost"
              size="sm"
              icon={<Icon icon={DownloadOutline} />}
              aria-label={t("pz-reports:download_named", { name: isolated(report.title) })}
              nativeButton={false}
              render={<a href={address(report, false)} download aria-label={t("pz-reports:download")} />}
            />
          )}
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="ghost"
                  size="sm"
                  icon={<Icon icon={MoreHorizontalOutline} />}
                  aria-label={t("pz-reports:more", { name: isolated(report.title) })}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              {report.file_url && (
                <MenuItem
                  icon={<Icon icon={NewTabArrowOutline} />}
                  label={t("pz-reports:open")}
                  render={
                    <a
                      href={address(report, true)}
                      target="_blank"
                      rel="noreferrer"
                      aria-label={t("pz-reports:open")}
                    />
                  }
                />
              )}
              {report.can.includes("make_again") && (
                <MenuItem
                  icon={<Icon icon={RefreshOutline} />}
                  label={t("pz-reports:again")}
                  disabled={isBusy}
                  onClick={() => void act(() => reportsService.again(report.id), t("pz-reports:being_made"))}
                />
              )}
              {report.can.includes("delete") && (
                <>
                  <MenuSeparator />
                  <MenuItem
                    icon={<Icon icon={DeleteOutline} />}
                    label={t("pz-reports:delete")}
                    onClick={() => setDeleting(report)}
                  />
                </>
              )}
            </MenuContent>
          </Menu>
        </div>
      ),
    },
  ];

  return (
    <>
      <DataTable columns={columns} data={reports} keyExtractor={({ id }) => id} />
      <ConfirmDialog
        isOpen={!!deleting}
        isSubmitting={isBusy}
        variant="danger"
        title={t("pz-reports:delete_ask.title", { name: isolated(deleting?.title ?? "") })}
        content={t("pz-reports:delete_ask.text")}
        primaryButtonText={{ default: t("pz-reports:delete"), loading: t("pz-reports:delete") }}
        handleClose={() => setDeleting(null)}
        handleSubmit={() =>
          deleting ? act(() => reportsService.remove(deleting.id), t("pz-reports:deleted")) : undefined
        }
      />
    </>
  );
}
