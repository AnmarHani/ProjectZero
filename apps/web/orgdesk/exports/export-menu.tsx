// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { Menu, MenuContent, MenuFooter, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { ExportOutline } from "@makeplane/propel/icons";
import { dismissToast, setToast, updateToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { useIssues } from "@/hooks/store/use-issues";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { FORMATS, exportQuery, savedViewId, switchedOnColumns } from "./query";
import type { TExportFormat } from "./query";
import { exportsService } from "./service";

/** The lists that have "Export": a project's work items, a cycle, a module, a project view and a workspace view. */
export type TExportKind =
  | EIssuesStoreType.PROJECT
  | EIssuesStoreType.CYCLE
  | EIssuesStoreType.MODULE
  | EIssuesStoreType.PROJECT_VIEW
  | EIssuesStoreType.GLOBAL;

const save = (file: Blob, name: string) => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
};

/**
 * "Export" in the header of a list of work items (design-ui 8.34). The file holds the rows the list finds with its
 * current filters and order, and the columns that are switched on. The server finds them again with the person's own
 * access, so the file holds nothing that the list would not show.
 */
export const OrgdeskExportWorkItems = observer(function OrgdeskExportWorkItems({ kind }: { kind: TExportKind }) {
  const { t } = useTranslation();
  const { projectId, cycleId, moduleId, viewId, globalViewId } = useParams();
  const { issues, issuesFilter } = useIssues(kind);
  const [isPreparing, setIsPreparing] = useState(false);

  const listId = {
    [EIssuesStoreType.PROJECT]: projectId,
    [EIssuesStoreType.CYCLE]: cycleId,
    [EIssuesStoreType.MODULE]: moduleId,
    [EIssuesStoreType.PROJECT_VIEW]: viewId,
    [EIssuesStoreType.GLOBAL]: globalViewId,
  }[kind]?.toString();
  if (!listId) return null;
  const count = issues.getGroupIssueCount(undefined, undefined, false) ?? 0;

  const download = async (format: TExportFormat) => {
    setIsPreparing(true);
    const toast = setToast({ type: "loading", title: t("od-exports:preparing") });
    try {
      const query = issuesFilter.getFilterParams(
        { canGroup: false, perPageCount: 1 },
        listId,
        undefined,
        undefined,
        undefined
      );
      const { file, name } = await exportsService.workItems({
        project: kind === EIssuesStoreType.GLOBAL ? null : (projectId?.toString() ?? null),
        cycle: kind === EIssuesStoreType.CYCLE ? listId : null,
        module: kind === EIssuesStoreType.MODULE ? listId : null,
        view:
          kind === EIssuesStoreType.PROJECT_VIEW
            ? listId
            : kind === EIssuesStoreType.GLOBAL
              ? savedViewId(listId)
              : null,
        params: exportQuery(query),
        columns: switchedOnColumns(issuesFilter.issueFilters?.displayProperties),
        format,
      });
      dismissToast(toast);
      save(file, name ?? `${t("od-exports:file_name")}.${format}`);
    } catch (refusal) {
      const { message } = refusal as TOdError;
      updateToast(toast, {
        type: "error",
        title: t("od-exports:not_made"),
        message: message || t("od-exports:try_again"),
      });
    }
    setIsPreparing(false);
  };

  return (
    <Menu>
      <MenuTrigger
        render={
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            icon={<Icon icon={ExportOutline} />}
            label={t("od-exports:export")}
            loading={isPreparing}
          />
        }
      />
      <MenuContent side="bottom" align="end">
        {FORMATS.map((format) => (
          <MenuItem key={format} label={t(`od-exports:format.${format}`)} onClick={() => void download(format)} />
        ))}
        <MenuFooter>
          <p className="max-w-60 px-3 py-2 text-body-xs-regular text-tertiary">{t("od-exports:what", { count })}</p>
        </MenuFooter>
      </MenuContent>
    </Menu>
  );
});
