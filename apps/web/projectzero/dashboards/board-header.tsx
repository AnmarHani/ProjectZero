// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from "@makeplane/propel/components/menu";
import {
  CopyOutline,
  DashboardsOutline,
  DeleteOutline,
  EditOutline,
  ExportOutline,
  FullScreenOutline,
  MembersOutline,
  MoreHorizontalOutline,
  PinOutline,
  UnpinOutline,
} from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { Header } from "@plane/blocks/layout";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { useAppRouter } from "@/hooks/use-app-router";
import { label } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "./dashboard.service";
import { ExportPdfDialog } from "./export-pdf/export-pdf";
import { DASHBOARD_TOOLBAR } from "./extensions";
import { dashboardListHref } from "./places";
import { RenameDialog } from "./rename-dialog";
import type { TDashboard } from "./types";
import { useMakeDashboard, usePin, useReloadLists } from "./use-dashboard-actions";

type Props = {
  workspaceSlug: string;
  dashboard?: TDashboard;
  editMode: boolean;
  onToggle: () => void;
  onFullScreen: () => void;
  busy: boolean;
};

/** Where the reader is, and what can be done with the whole dashboard. */
export function DashboardHeader({ workspaceSlug, dashboard, editMode, onToggle, onFullScreen, busy }: Props) {
  const { t, currentLocale } = useTranslation();
  const router = useAppRouter();
  const { mutate } = useSWRConfig();
  const reload = useReloadLists();
  const pin = usePin();
  const { copy, busy: copying } = useMakeDashboard(workspaceSlug);
  const [open, setOpen] = useState<"rename" | "delete" | "export" | null>(null);
  const [isGoing, setIsGoing] = useState(false);
  const name = dashboard ? label(dashboard.name, currentLocale) : "";
  const listHref = dashboardListHref(workspaceSlug, dashboard);
  const isTemplate = !!dashboard && (dashboard.ready_made || !!dashboard.project);

  const remove = async () => {
    if (!dashboard) return;
    setIsGoing(true);
    try {
      await dashboardService.remove(dashboard.id);
      reload();
      setToast({ type: "success", title: t("pz-dashboards:delete.done", { name }) });
      router.push(listHref);
    } catch (refusal) {
      setIsGoing(false);
      setOpen(null);
      setToast({ type: "error", title: (refusal as TPzError).message || t("pz-common:try_again") });
    }
  };

  return (
    <>
      <Header>
        <Header.LeftItem className="min-w-0 overflow-hidden">
          <Breadcrumbs isLoading={!dashboard}>
            <Breadcrumbs.Item
              component={
                <BreadcrumbLink
                  label={t(dashboard?.ready_made ? "pz-dashboards:tabs.ready_made" : "pz-dashboards:title")}
                  href={listHref}
                  icon={<DashboardsOutline className="size-4 text-tertiary" />}
                />
              }
            />
            <Breadcrumbs.Item
              component={
                <BreadcrumbLink
                  label={name}
                  icon={
                    dashboard?.is_shared ? (
                      <MembersOutline className="size-4 text-tertiary" aria-label={t("pz-dashboards:list.shared")} />
                    ) : undefined
                  }
                  isLast
                />
              }
              isLast
            />
          </Breadcrumbs>
        </Header.LeftItem>
        {dashboard && (
          <Header.RightItem className="shrink-0">
            {DASHBOARD_TOOLBAR.filter(({ placement }) => placement === "always").map(({ key, Item }) => (
              <Item key={key} dashboard={dashboard} />
            ))}
            {isTemplate &&
              // On a phone the whole sentence would leave no room for the name.
              (["max-md:hidden", "md:hidden"] as const).map((place) => (
                <span key={place} className={place}>
                  <Button
                    variant={dashboard.ready_made ? "primary" : "secondary"}
                    size="md"
                    stretch="auto"
                    label={t(place === "md:hidden" ? "pz-dashboards:ready.copy_short" : "pz-dashboards:ready.copy")}
                    loading={!!copying}
                    onClick={() => void copy(dashboard)}
                  />
                </span>
              ))}
            {dashboard.can_edit && (
              <Button
                variant={editMode ? "primary" : "secondary"}
                size="md"
                stretch="auto"
                disabled={busy}
                label={t(editMode ? "pz-dashboards:page.done" : "pz-dashboards:page.edit")}
                onClick={onToggle}
              />
            )}
            <Menu>
              <MenuTrigger
                render={
                  <IconButton
                    variant="secondary"
                    size="md"
                    aria-label={t("pz-dashboards:page.more")}
                    icon={<Icon icon={MoreHorizontalOutline} />}
                  />
                }
              />
              <MenuContent side="bottom" align="end">
                {dashboard.is_pinned !== undefined && (
                  <MenuItem
                    icon={<Icon icon={dashboard.is_pinned ? UnpinOutline : PinOutline} />}
                    label={t(dashboard.is_pinned ? "pz-dashboards:pin.remove" : "pz-dashboards:pin.add")}
                    onClick={() => void pin(dashboard)}
                  />
                )}
                <MenuItem
                  icon={<Icon icon={FullScreenOutline} />}
                  label={t("pz-dashboards:page.full_screen")}
                  onClick={onFullScreen}
                />
                <MenuItem
                  icon={<Icon icon={ExportOutline} />}
                  label={t("pz-dashboard-pdf:export")}
                  onClick={() => setOpen("export")}
                />
                {!isTemplate && (
                  <MenuItem
                    icon={<Icon icon={CopyOutline} />}
                    label={t("pz-dashboards:page.duplicate")}
                    disabled={!!copying}
                    onClick={() => void copy(dashboard)}
                  />
                )}
                {dashboard.can_edit && (
                  <MenuItem
                    icon={<Icon icon={EditOutline} />}
                    label={t("pz-dashboards:page.rename")}
                    onClick={() => setOpen("rename")}
                  />
                )}
                {(dashboard.is_mine || (dashboard.project && dashboard.can_edit)) && (
                  <>
                    <MenuSeparator />
                    <MenuItem
                      variant="danger"
                      icon={<Icon icon={DeleteOutline} />}
                      label={t("pz-dashboards:page.delete")}
                      onClick={() => setOpen("delete")}
                    />
                  </>
                )}
              </MenuContent>
            </Menu>
          </Header.RightItem>
        )}
      </Header>
      {dashboard && open === "export" && <ExportPdfDialog dashboard={dashboard} onClose={() => setOpen(null)} />}
      {dashboard && open === "rename" && (
        <RenameDialog
          dashboard={dashboard}
          onClose={() => setOpen(null)}
          onRenamed={(renamed) => {
            setOpen(null);
            void mutate((key) => Array.isArray(key) && key[0] === "pz-dashboard" && key[2] === renamed.id, renamed, {
              revalidate: false,
            });
            reload();
          }}
        />
      )}
      <ConfirmDialog
        isOpen={open === "delete"}
        isSubmitting={isGoing}
        title={t("pz-dashboards:delete.title", { name })}
        content={t("pz-dashboards:delete.text")}
        handleClose={() => setOpen(null)}
        handleSubmit={() => void remove()}
      />
    </>
  );
}
