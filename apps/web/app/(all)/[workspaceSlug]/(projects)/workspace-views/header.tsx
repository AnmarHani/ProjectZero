/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useMemo, useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// plane imports
import { EIssueFilterType, ISSUE_DISPLAY_FILTERS_BY_PAGE, DEFAULT_GLOBAL_VIEWS_LIST } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { LockOutline, ViewsOutline, WorkItemsOutline } from "@makeplane/propel/icons"; // PROJECTZERO-PATCH(W5)
import type { IIssueDisplayFilterOptions, IIssueDisplayProperties } from "@plane/types";
import { EIssuesStoreType, EIssueLayoutTypes } from "@plane/types";
import type { BreadcrumbNavigationItem } from "@plane/blocks/breadcrumb";
import { Breadcrumbs, BreadcrumbNavigationSelect } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
// components
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { SwitcherLabel } from "@/components/common/switcher-label";
import { DisplayFiltersSelection, FiltersDropdown } from "@/components/issues/issue-layouts/filters";
import { WorkItemFiltersToggle } from "@/components/work-item-filters/filters-toggle";
import { DefaultWorkspaceViewQuickActions } from "@/components/workspace/views/default-view-quick-action";
import { CreateUpdateWorkspaceViewModal } from "@/components/workspace/views/modal";
import { WorkspaceViewQuickActions } from "@/components/workspace/views/quick-action";
// hooks
import { useGlobalView } from "@/hooks/store/use-global-view";
import { useIssues } from "@/hooks/store/use-issues";
import { useAppRouter } from "@/hooks/use-app-router";
// PROJECTZERO-PATCH(W42) begin
import { allowedControls, displayOptions } from "@/projectzero/components/views/controls";
import { PrivateViewCopy, ProjectVariable } from "@/projectzero/components/views/view-controls";
import { WorkLayoutSelection } from "@/projectzero/work-surfaces/layout-selection";
// PROJECTZERO-PATCH(W42) end
import { SharingMark } from "@/projectzero/components/views/sharing-mark"; // PROJECTZERO-PATCH(W24)
import { ProjectZeroExportWorkItems } from "@/projectzero/exports/export-menu"; // PROJECTZERO-PATCH(WX4)

export const GlobalIssuesHeader = observer(function GlobalIssuesHeader() {
  // states
  const [createViewModal, setCreateViewModal] = useState(false);
  // router
  const router = useAppRouter();
  const { workspaceSlug, globalViewId: routerGlobalViewId } = useParams();
  const globalViewId = routerGlobalViewId ? routerGlobalViewId.toString() : undefined;
  // store hooks
  const {
    issues: { getGroupIssueCount },
    issuesFilter: { filters, updateFilters, selectedProject, selectProject }, // PROJECTZERO-PATCH(W42)
  } = useIssues(EIssuesStoreType.GLOBAL);
  const { getViewDetailsById, currentWorkspaceViews } = useGlobalView();
  const { t } = useTranslation();

  const issueFilters = globalViewId ? filters[globalViewId.toString()] : undefined;

  const activeLayout = issueFilters?.displayFilters?.layout;
  const viewDetails = globalViewId ? getViewDetailsById(globalViewId) : undefined;

  const handleDisplayFilters = useCallback(
    (updatedDisplayFilter: Partial<IIssueDisplayFilterOptions>) => {
      if (!workspaceSlug || !globalViewId) return;
      updateFilters(
        workspaceSlug.toString(),
        undefined,
        EIssueFilterType.DISPLAY_FILTERS,
        updatedDisplayFilter,
        globalViewId
      );
    },
    [workspaceSlug, updateFilters, globalViewId]
  );

  const handleDisplayProperties = useCallback(
    (property: Partial<IIssueDisplayProperties>) => {
      if (!workspaceSlug || !globalViewId) return;
      updateFilters(workspaceSlug.toString(), undefined, EIssueFilterType.DISPLAY_PROPERTIES, property, globalViewId);
    },
    [workspaceSlug, updateFilters, globalViewId]
  );

  const isLocked = viewDetails?.is_locked;
  const workItemsCount = getGroupIssueCount(undefined, undefined, false);

  const isDefaultView = DEFAULT_GLOBAL_VIEWS_LIST.find((view) => view.key === globalViewId);

  const defaultViewDetails = DEFAULT_GLOBAL_VIEWS_LIST.find((view) => view.key === globalViewId);

  const defaultOptions = DEFAULT_GLOBAL_VIEWS_LIST.map<BreadcrumbNavigationItem>((view) => ({
    key: view.key,
    label: t(view.i18n_label),
    content: <SwitcherLabel name={t(view.i18n_label)} LabelIcon={ViewsOutline} />,
  }));

  const workspaceOptions = (currentWorkspaceViews || []).map<BreadcrumbNavigationItem | undefined>((view) => {
    const _view = getViewDetailsById(view);
    if (!_view) return;
    return {
      key: _view.id,
      label: _view.name,
      content: <SwitcherLabel name={_view.name} LabelIcon={ViewsOutline} />,
    };
  });

  const switcherOptions = [...defaultOptions, ...workspaceOptions].filter(
    (option): option is BreadcrumbNavigationItem => option !== undefined
  );
  const currentLayoutFilters = useMemo(() => {
    const layout = activeLayout ?? EIssueLayoutTypes.SPREADSHEET;
    return ISSUE_DISPLAY_FILTERS_BY_PAGE.my_issues.layoutOptions[layout];
  }, [activeLayout]);

  // PROJECTZERO-PATCH(W42) begin
  const allowed = allowedControls(isDefaultView ? null : viewDetails);
  const visibleDisplay = displayOptions(currentLayoutFilters, allowed);
  if (!globalViewId)
    return (
      <>
        <CreateUpdateWorkspaceViewModal isOpen={createViewModal} onClose={() => setCreateViewModal(false)} />
        <Header>
          <Header.LeftItem>
            <ViewsOutline className="size-4 text-tertiary" />
            <h1 className="text-body-sm-medium">{t("pz-views:directory.title")}</h1>
          </Header.LeftItem>
          <Header.RightItem>
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("workspace_views.add_view")}
              onClick={() => setCreateViewModal(true)}
            />
          </Header.RightItem>
        </Header>
      </>
    );
  // PROJECTZERO-PATCH(W42) end
  if (globalViewId && !isDefaultView && !viewDetails) return null; // PROJECTZERO-PATCH(W24)

  return (
    <>
      <CreateUpdateWorkspaceViewModal isOpen={createViewModal} onClose={() => setCreateViewModal(false)} />
      {/* PROJECTZERO-PATCH(W24) begin */}
      <Header className="max-md:flex-col max-md:items-stretch max-md:gap-y-2">
        <Header.LeftItem className="min-w-0 flex-nowrap max-md:max-w-full">
          {/* PROJECTZERO-PATCH(W24) end */}
          <Breadcrumbs>
            {/* PROJECTZERO-PATCH(W5) begin: the page is called as in the sidebar. Its first view has the same name */}
            {globalViewId !== "all-issues" && (
              <Breadcrumbs.Item
                component={
                  <BreadcrumbLink
                    href={`/${workspaceSlug}/workspace-views/all-issues`}
                    label={t("pz-shell:navigation.all_work_items")}
                    icon={<WorkItemsOutline className="h-4 w-4 text-tertiary" />}
                  />
                }
              />
            )}
            {/* PROJECTZERO-PATCH(W5) end */}
            <Breadcrumbs.Item
              component={
                <BreadcrumbNavigationSelect
                  selectedItemKey={globalViewId || ""}
                  navigationItems={switcherOptions}
                  onChange={(value: string) => {
                    router.push(`/${workspaceSlug}/workspace-views/${value}`);
                  }}
                  label={viewDetails?.name ?? t(defaultViewDetails?.i18n_label ?? "")}
                  icon={<ViewsOutline className="size-4 shrink-0 text-tertiary" />}
                  placeholder={t("views")}
                  searchPlaceholder={t("common.search.label")}
                  emptyMessage={t("common.search.no_matches_found")}
                  suffix={
                    workItemsCount && workItemsCount > 0 ? (
                      <Tooltip label={`${workItemsCount} ${t("issue.label", { count: workItemsCount })}`} side="bottom">
                        <Badge variant="brand" size="xs" label={String(workItemsCount)} />
                      </Tooltip>
                    ) : null
                  }
                  isLast
                />
              }
              isLast
            />
          </Breadcrumbs>
          {viewDetails && <SharingMark view={viewDetails} />} {/* PROJECTZERO-PATCH(W24) */}
          {isLocked && (
            <Badge variant="neutral" size="sm" startIcon={<Icon icon={LockOutline} />} label={t("common.locked")} />
          )}
        </Header.LeftItem>

        <Header.RightItem className="items-center max-md:flex-wrap max-md:justify-start max-md:gap-1">
          <ProjectZeroExportWorkItems kind={EIssuesStoreType.GLOBAL} /> {/* PROJECTZERO-PATCH(WX4) */}
          {/* PROJECTZERO-PATCH(W42) begin */}
          {allowed.has("layout") && (
            <WorkLayoutSelection activeLayout={activeLayout} onChange={(layout) => handleDisplayFilters({ layout })} />
          )}
          {!isDefaultView && viewDetails && allowed.has("project") && (
            <ProjectVariable
              project={selectedProject[globalViewId]}
              update={(project) => selectProject(String(workspaceSlug), globalViewId, project)}
            />
          )}
          {allowed.has("filters") && (
            <WorkItemFiltersToggle entityType={EIssuesStoreType.GLOBAL} entityId={globalViewId} />
          )}
          {visibleDisplay && (
            <FiltersDropdown title={t("common.display")} placement="bottom-end">
              <DisplayFiltersSelection
                layoutDisplayFiltersOptions={visibleDisplay}
                displayFilters={issueFilters?.displayFilters ?? {}}
                handleDisplayFiltersUpdate={handleDisplayFilters}
                displayProperties={issueFilters?.displayProperties ?? {}}
                handleDisplayPropertiesUpdate={handleDisplayProperties}
              />
            </FiltersDropdown>
          )}
          {viewDetails && !isDefaultView ? (
            <PrivateViewCopy
              key={viewDetails.id}
              view={viewDetails}
              current={issueFilters}
              selectedProject={selectedProject[globalViewId]}
              workspaceSlug={String(workspaceSlug)}
            />
          ) : (
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("workspace_views.add_view")}
              onClick={() => setCreateViewModal(true)}
            />
          )}
          {/* PROJECTZERO-PATCH(W42) end */}
          <div className="hidden md:block">
            {viewDetails && <WorkspaceViewQuickActions workspaceSlug={workspaceSlug?.toString()} view={viewDetails} />}
            {isDefaultView && defaultViewDetails && (
              <DefaultWorkspaceViewQuickActions workspaceSlug={workspaceSlug?.toString()} view={defaultViewDetails} />
            )}
          </div>
        </Header.RightItem>
      </Header>
    </>
  );
});
