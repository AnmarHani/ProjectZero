// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useParams } from "react-router";
import { HierarchyOutline, UserOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { PriorityIcon } from "@plane/blocks/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { ListLayoutLoader } from "@/components/ui/loader/layouts/list-layout-loader";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { ListGroup } from "@/projectzero/components/list-group";
import { resolveService } from "@/projectzero/services/resolve.service";
import { ProjectZeroRequestPanel } from "../detail/request-panel";
import { useOpenRequest } from "../detail/use-open-request";
import { requestHref } from "../detail/which-item";
import { LoadMore } from "../list/load-more";
import { useRequestPages } from "../list/use-request-pages";
import { RequestStatusIcon } from "../status-chip";
import { RequestTypeIcon } from "../type-icon";
import { ResolveDisplayMenu, useResolveDisplay } from "./display-menu";
import { groupToResolve } from "./groups";
import type { TResolveDisplay, TResolveGroup } from "./groups";
import { ResolveRow } from "./resolve-row";

/** The icon and the name of a group. All its requests have them in common. */
function useHeading({ groupBy }: TResolveDisplay) {
  const { t } = useTranslation();
  return ({ rows: [{ pz, priority }] }: TResolveGroup) => {
    if (groupBy === "status")
      return {
        icon: <RequestStatusIcon status={pz.status.standard} className="size-4" />,
        // A department may have several names for it.
        name: t(`pz-dashboards:filters.status.${pz.status.standard}`),
      };
    if (groupBy === "type") return { icon: <RequestTypeIcon type={pz.type} size={16} />, name: pz.type.label };
    if (groupBy === "priority")
      return { icon: <PriorityIcon priority={priority ?? "none"} className="size-4" />, name: t(priority ?? "none") };
    const look = { className: "size-4 shrink-0 text-tertiary", "aria-hidden": true };
    if (pz.group === "mine") return { icon: <UserOutline {...look} />, name: t("pz-to-resolve:group.mine") };
    return {
      icon: <HierarchyOutline {...look} />,
      name: t("pz-to-resolve:group.unassigned", { department: pz.department.label }),
    };
  };
}

/** What the person resolves and what they may take, and the open request beside it. */
export function ToResolveTab() {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { rows, error, reload, ...more } = useRequestPages("to-resolve", resolveService.list);
  const { display } = useResolveDisplay();
  const headingOf = useHeading(display);
  const { number: openNumber, open, close } = useOpenRequest();
  const [collapsed, setCollapsed] = useState<string[]>([]);

  const toggle = (key: string) =>
    setCollapsed((keys) => (keys.includes(key) ? keys.filter((other) => other !== key) : [...keys, key]));

  const content = () => {
    if (!rows && error) return <CouldNotLoad title={t("pz-requests:could_not_load")} retry={reload} />;
    if (!rows) return <ListLayoutLoader />;
    if (rows.length === 0)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="work-item"
          assetClassName="size-40"
          title={t("pz-to-resolve:empty")}
          description={t("pz-to-resolve:empty_text")}
        />
      );
    return (
      <>
        {groupToResolve(rows, display).map((group) => {
          const { icon, name } = headingOf(group);
          return (
            <ListGroup
              key={group.key}
              name={name}
              heading={
                <>
                  {icon}
                  <bdi className="truncate text-body-sm-medium text-primary">{name}</bdi>
                  <span className="text-body-xs-medium text-tertiary">{group.rows.length}</span>
                </>
              }
              isExpanded={!collapsed.includes(group.key)}
              onToggle={() => toggle(group.key)}
            >
              {group.rows.map((row) => (
                <ResolveRow
                  key={row.id}
                  row={row}
                  href={requestHref(workspaceSlug, row.pz.number)}
                  isOpen={row.pz.number === openNumber}
                  onOpen={() => open(row.pz.number)}
                />
              ))}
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
        <ResolveDisplayMenu />
      </Row>
      <div
        role="group"
        aria-label={t("pz-requests:tab.to_resolve")}
        tabIndex={-1}
        data-request-list
        className="vertical-scrollbar scrollbar-lg min-h-0 flex-1 overflow-y-auto outline-none"
      >
        {content()}
      </div>
      {openNumber && <ProjectZeroRequestPanel number={openNumber} onClose={close} />}
    </div>
  );
}
