/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Badge } from "@makeplane/propel/components/badge";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { Icon } from "@makeplane/propel/components/icon";
import { DownloadOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
import type { IExportData } from "@plane/types";
import { getDate, renderFormattedDate } from "@plane/utils";
import { useProject } from "@/hooks/store/use-project"; // PROJECTZERO-PATCH(W50)

type RowData = IExportData;
const checkExpiry = (inputDateString: string) => {
  const currentDate = new Date();
  const expiryDate = getDate(inputDateString);
  if (!expiryDate) return false;
  expiryDate.setDate(expiryDate.getDate() + 7);
  return expiryDate > currentDate;
};
export const useExportColumns = () => {
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
  const { getProjectById } = useProject(); // PROJECTZERO-PATCH(W50)
  const columns = [
    // PROJECTZERO-PATCH(W50) begin: what was exported in the place of who did it, which is always the reader
    {
      key: "What",
      content: t("pz-exports:page.what"),
      tdRender: ({ name, project }: RowData) => {
        const only = project.length === 1 && getProjectById(project[0])?.name;
        const kind = name === "list" ? "list" : "projects";
        return (
          <span className="text-body-xs-medium text-primary">
            {only
              ? t(`pz-exports:page.row.${kind}_in`, { name: `\u2068${only}\u2069` })
              : t(`pz-exports:page.row.${kind}`, { count: project.length })}
          </span>
        );
      },
    },
    // PROJECTZERO-PATCH(W50) end
    {
      key: "Exported On",
      content: t("pz-screens:exports.on"), // PROJECTZERO-PATCH(W20)
      tdRender: (rowData: RowData) => <span>{renderFormattedDate(rowData.created_at)}</span>,
    },
    {
      key: "Format",
      content: t("workspace_settings.settings.exports.format"), // PROJECTZERO-PATCH(W20)
      tdRender: (rowData: RowData) => (
        <span className="text-body-xs-regular">
          {rowData.provider === "csv"
            ? "CSV"
            : rowData.provider === "xlsx"
              ? "Excel" // a product name
              : rowData.provider === "json"
                ? "JSON"
                : ""}
        </span>
      ),
    },
    {
      key: "Status",
      content: t("common.status"), // PROJECTZERO-PATCH(W20)
      tdRender: (rowData: RowData) => (
        <Badge
          size="sm"
          variant={
            rowData.status === "completed"
              ? "success"
              : rowData.status === "processing"
                ? "warning"
                : rowData.status === "failed"
                  ? "danger"
                  : rowData.status === "expired"
                    ? "orange"
                    : "neutral"
          }
          render={<span className="capitalize" />}
          label={t(`pz-screens:exports.status.${rowData.status}`)} // PROJECTZERO-PATCH(W20)
        />
      ),
    },
    {
      key: "Download",
      content: t("page_navigation_pane.tabs.assets.download_button"), // PROJECTZERO-PATCH(W20)
      tdRender: (rowData: RowData) =>
        // PROJECTZERO-PATCH(W50): the file of a list went straight to the person's device
        rowData.name === "list" ? (
          <span className="text-body-xs-regular text-tertiary">{t("pz-exports:page.row.saved")}</span>
        ) : checkExpiry(rowData.created_at) ? (
          <>
            {rowData.status == "completed" ? (
              <div className="flex flex-col">
                <AnchorButton
                  variant="primary"
                  size="md"
                  target="_blank"
                  href={rowData?.url}
                  rel="noopener noreferrer"
                  icon={<Icon icon={DownloadOutline} />}
                  label={t("page_navigation_pane.tabs.assets.download_button")} // PROJECTZERO-PATCH(W20)
                />
              </div>
            ) : (
              "-"
            )}
          </>
        ) : (
          <div className="text-caption-sm-regular text-danger-primary">
            {/* PROJECTZERO-PATCH(W20) */}
            {t("workspace_settings.settings.api_tokens.expired")}
          </div>
        ),
    },
  ];
  return columns;
};
