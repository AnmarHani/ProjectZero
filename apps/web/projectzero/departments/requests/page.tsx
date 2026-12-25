// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { useParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { EIssueLayoutTypes } from "@plane/types";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { ListLayoutLoader } from "@/components/ui/loader/layouts/list-layout-loader";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { DepartmentHeader } from "@/projectzero/components/departments/page";
import { ListGroup } from "@/projectzero/components/list-group";
import { NotFound } from "@/projectzero/components/not-found";
import { ProjectZeroRequestPanel } from "@/projectzero/components/requests/detail/request-panel";
import { useOpenRequest } from "@/projectzero/components/requests/detail/use-open-request";
import { requestHref } from "@/projectzero/components/requests/detail/which-item";
import { LoadMore } from "@/projectzero/components/requests/list/load-more";
import { useTree } from "@/projectzero/places/use-tree";
import { RequestBoard } from "./board";
import type { TLink } from "./board";
import { RequestCalendar } from "./calendar";
import { groupsOf } from "./groups";
import type { TRow } from "./groups";
import { Filters, NewRequest, useLayout } from "./header";
import { DepartmentRequestRow } from "./row";
import { useRequests } from "./use-requests";

export function DepartmentRequests({ code }: { code: string }) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { tree, error: treeError, reload } = useTree();
  const department = tree?.departments.find((one) => one.code === code && one.requests);
  const list = useRequests(department?.id);
  const { number, open, close } = useOpenRequest();
  const [collapsed, setCollapsed] = useState<string[]>([]);
  const layout = useLayout();
  const title = t("pz-requests:requests");
  const filtered = !!(list.type || list.team || list.filter !== "all");
  if ((tree && !department) || list.error?.code === "not_found") return <NotFound />;

  function heading(row: TRow, key: string) {
    switch (list.group) {
      case "status":
        // The department may have several names for it.
        return t(`pz-dashboards:filters.status.${row.status.standard}`);
      case "type":
        return row.type.label;
      case "team":
        return row.team?.label ?? t("pz-department-requests:no_team");
      case "resolver":
        return row.assignees.find((person) => person.id === key)?.display_name ?? t("pz-requests:not_assigned");
      case "requester":
        return row.requester?.display_name ?? t("pz-department-requests:unknown");
      case "priority":
        return t(row.priority ?? "none");
    }
  }

  const content = () => {
    if (list.error || (!tree && treeError))
      return <CouldNotLoad title={t("pz-department-requests:failed")} retry={list.error ? list.retry : reload} />;
    if (!list.rows) return <ListLayoutLoader />;
    if (!list.rows.length)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="work-item"
          assetClassName="size-40"
          title={t(filtered ? "pz-department-requests:no_match" : "pz-department-requests:empty")}
          customButton={
            filtered && (
              <Button
                label={t("pz-department-requests:clear")}
                variant="secondary"
                size="md"
                stretch="auto"
                onClick={list.clear}
              />
            )
          }
        />
      );
    const linkOf = (row: TRow): TLink => ({
      href: requestHref(workspaceSlug, row.ref),
      isOpen: number === row.ref,
      onOpen: () => open(row.ref),
    });
    const groups = (rows: TRow[]) =>
      groupsOf(rows, list.group).map(({ key, rows: grouped }) => ({
        key: `${list.group}:${key}`,
        name: heading(grouped[0], key),
        rows: grouped,
      }));
    const listOf = (rows: TRow[]) =>
      groups(rows).map(({ key, name, rows: grouped }) => (
        <ListGroup
          key={key}
          name={name}
          isExpanded={!collapsed.includes(key)}
          onToggle={() =>
            setCollapsed((keys) => (keys.includes(key) ? keys.filter((other) => other !== key) : [...keys, key]))
          }
          heading={
            <>
              <bdi className="truncate text-body-sm-medium text-primary">{name}</bdi>
              <span className="text-body-xs-medium text-tertiary">{grouped.length}</span>
            </>
          }
        >
          {grouped.map((row) => (
            <DepartmentRequestRow key={row.id} row={row} {...linkOf(row)} />
          ))}
        </ListGroup>
      ));
    const more = <LoadMore {...list.more} />;
    if (layout[0] === EIssueLayoutTypes.KANBAN)
      return (
        <div className="flex size-full flex-col">
          <div className="min-h-0 flex-1">
            <RequestBoard
              rows={list.rows}
              statuses={list.statuses}
              groups={list.group === "status" ? undefined : groups(list.rows)}
              linkOf={linkOf}
            />
          </div>
          {more}
        </div>
      );
    if (layout[0] === EIssueLayoutTypes.CALENDAR)
      return (
        <>
          <RequestCalendar rows={list.rows}>{listOf}</RequestCalendar>
          {more}
        </>
      );
    return (
      <>
        {listOf(list.rows)}
        {more}
      </>
    );
  };
  return (
    <>
      <DepartmentHeader
        label={department?.label ?? ""}
        path={[{ label: title }]}
        actions={department && <NewRequest department={department.id} type={list.type} />}
      />
      <ContentWrapper>
        <PageHead title={department ? `${department.label} · ${title}` : title} />
        <div className="flex size-full flex-col overflow-hidden">
          <Filters list={list} layout={layout} />
          <div
            data-request-list
            role="group"
            aria-label={title}
            tabIndex={-1}
            className="vertical-scrollbar scrollbar-lg min-h-0 flex-1 overflow-y-auto outline-none"
          >
            {content()}
          </div>
        </div>
        {number && <ProjectZeroRequestPanel number={number} onClose={close} />}
      </ContentWrapper>
    </>
  );
}
