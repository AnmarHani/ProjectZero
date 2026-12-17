// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { HierarchyOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { ListLayoutLoader } from "@/components/ui/loader/layouts/list-layout-loader";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { ListGroup } from "@/orgdesk/components/list-group";
import { requestService } from "@/orgdesk/services/request.service";
import { OrgdeskRequestPanel } from "../detail/request-panel";
import { useOpenRequest } from "../detail/use-open-request";
import { requestHref } from "../detail/which-item";
import { openNewRequest } from "../new-request/open";
import { RequestStatusIcon } from "../status-chip";
import { RequestTypeIcon } from "../type-icon";
import type { TRequestRow } from "../types";
import { RequestDisplayMenu, useRequestDisplay } from "./display-menu";
import { groupRequests } from "./groups";
import type { TDisplay, TGroup } from "./groups";
import { LoadMore } from "./load-more";
import { OrgdeskRequestRow } from "./request-row";
import { useRequestPages } from "./use-request-pages";

/** The icon and the name of a group. All its requests have them in common. */
function useHeading({ groupBy }: TDisplay) {
  const { t } = useTranslation();
  return ({ key, rows: [{ od }] }: TGroup) => {
    if (groupBy === "status")
      return { icon: <RequestStatusIcon status={od.status.standard} className="size-4" />, name: od.status.label };
    if (groupBy === "type") return { icon: <RequestTypeIcon type={od.type} size={16} />, name: od.type.label };
    if (groupBy === "department")
      return {
        icon: <HierarchyOutline className="size-4 text-tertiary" aria-hidden="true" />,
        name: od.department.label,
      };
    return { name: t(`od-requests:group.${key}`) };
  };
}

/** Everything the person asked for, and the open request beside it. */
export function RequestsTab() {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { rows: all, error, reload, ...more } = useRequestPages("mine", requestService.mine);
  // Those not sent yet are in the tab "Drafts".
  const requests = all?.filter(({ od }) => od.group !== "draft");
  const { display, setDisplay } = useRequestDisplay();
  const headingOf = useHeading(display);
  const { number: openNumber, open, close } = useOpenRequest();
  const [collapsed, setCollapsed] = useState(["closed"]);

  const toggle = (key: string) =>
    setCollapsed((keys) => (keys.includes(key) ? keys.filter((other) => other !== key) : [...keys, key]));

  const row = (request: TRequestRow) => {
    const { number } = request.od;
    return (
      <OrgdeskRequestRow
        key={request.id}
        request={request}
        href={requestHref(workspaceSlug, number)}
        isOpen={number === openNumber}
        onOpen={() => void open(number)}
      />
    );
  };

  const content = () => {
    if (!requests && error) return <CouldNotLoad title={t("od-requests:could_not_load")} retry={reload} />;
    if (!requests) return <ListLayoutLoader />;
    if (requests.length === 0)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="work-item"
          assetClassName="size-40"
          title={t("od-requests:empty")}
          customButton={
            <Button
              size="lg"
              variant="primary"
              stretch="auto"
              label={t("od-requests:new")}
              onClick={() => openNewRequest()}
            />
          }
        />
      );

    const groups = groupRequests(requests, display);
    return (
      <>
        {groups.length === 0 && (
          <EmptyStateDetailed
            align="center"
            title={t("od-requests:only_closed")}
            customButton={
              <Button
                size="lg"
                variant="secondary"
                stretch="auto"
                label={t("od-requests:show_closed")}
                onClick={() => setDisplay({ showClosed: true })}
              />
            }
          />
        )}
        {groups.map((group) => {
          const { key, rows } = group;
          const { icon, name } = headingOf(group);
          if (display.groupBy === "none")
            return (
              <section key={key} aria-label={name}>
                {rows.map(row)}
              </section>
            );
          return (
            <ListGroup
              key={key}
              name={name}
              heading={
                <>
                  {icon}
                  <bdi className="truncate text-body-sm-medium text-primary">{name}</bdi>
                  <span className="text-body-xs-medium text-tertiary">{rows.length}</span>
                </>
              }
              isExpanded={!collapsed.includes(key)}
              onToggle={() => toggle(key)}
            >
              {rows.map(row)}
            </ListGroup>
          );
        })}
        <LoadMore {...more} />
      </>
    );
  };

  return (
    <div className="flex size-full flex-col overflow-hidden">
      {/* On wider screens it is in the page header, where Plane has it. */}
      <Row className="flex shrink-0 justify-end border-b border-subtle py-2 md:hidden">
        <RequestDisplayMenu />
      </Row>
      <div
        role="group"
        aria-label={t("od-requests:tab.requests")}
        tabIndex={-1}
        data-request-list
        className="vertical-scrollbar scrollbar-lg min-h-0 flex-1 overflow-y-auto outline-none"
      >
        {content()}
      </div>
      {openNumber && <OrgdeskRequestPanel number={openNumber} onClose={close} />}
    </div>
  );
}
