// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useState } from "react";
import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Input } from "@makeplane/propel/components/input";
import { Menu, MenuContent, MenuTrigger } from "@makeplane/propel/components/menu";
import { Switch } from "@makeplane/propel/components/switch";
import { AddOutline, DashboardsOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { LineChart } from "@plane/blocks/charts/line-chart";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { OrgdeskDashboardGrid } from "@/orgdesk/dashboards/grid/grid";
import { place } from "@/orgdesk/dashboards/grid/layout";
import type { TGridWidget } from "@/orgdesk/dashboards/grid/layout";
import { OrgdeskMoveItems, useCanArrange } from "@/orgdesk/dashboards/grid/move-menu";
import { OrgdeskWidgetHeader } from "@/orgdesk/dashboards/grid/widget-header";
import { OrgdeskExportPdf } from "@/orgdesk/dashboards/export-pdf/export-pdf";

const AN_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const NUMBER = { w: 2, h: 1 };
const CHART = { w: 3, h: 2 };

const FEW: TGridWidget[] = [
  { id: "open", x: 0, y: 0, w: 3, h: 1, min: NUMBER },
  { id: "late", x: 3, y: 0, w: 3, h: 1, min: NUMBER },
  { id: "resolved", x: 6, y: 0, w: 3, h: 1, min: NUMBER },
  { id: "time", x: 9, y: 0, w: 3, h: 1, min: NUMBER },
  { id: "types", x: 0, y: 1, w: 6, h: 3, min: CHART },
  { id: "weeks", x: 6, y: 1, w: 6, h: 3, min: CHART },
  { id: "notes", x: 0, y: 4, w: 4, h: 2, min: NUMBER },
];

const add = (widgets: TGridWidget[]): TGridWidget[] => {
  const number = widgets.length + 1;
  return [...widgets, { id: `${number}`, ...place(widgets, 3 + (number % 3), 1 + (number % 3)), min: NUMBER }];
};

const many = () => {
  let widgets = FEW;
  while (widgets.length < 30) widgets = add(widgets);
  return widgets;
};

const WEEKS = [14, 18, 16, 25, 31].map((count, i) => ({ key: `w${i}`, name: `W${47 + i}`, count }));

const BODIES: Record<string, ReactNode> = {
  open: 23,
  late: 2,
  resolved: 31,
  time: "6:10",
  types: (
    <div className="flex h-full flex-col justify-around">
      {[100, 79, 64, 29].map((share) => (
        <div key={share} className="h-2.5 rounded-xs bg-accent-primary" style={{ width: `${share}%` }} />
      ))}
    </div>
  ),
  weeks: (
    <div dir="ltr" className="size-full">
      <LineChart
        className="size-full"
        data={WEEKS}
        lines={[
          {
            key: "count",
            label: "",
            dashedLine: false,
            fill: "var(--bg-accent-primary)",
            stroke: "var(--bg-accent-primary)",
            showDot: true,
            smoothCurves: false,
          },
        ]}
        xAxis={{ key: "name" }}
        yAxis={{ key: "count" }}
      />
    </div>
  ),
};

const Example = ({ id }: { id: string }) => {
  const { t } = useTranslation();
  const canArrange = useCanArrange();
  const isNamed = FEW.some((widget) => widget.id === id);
  const name = t(`od-dashboard-grid:example.${isNamed ? id : "one"}`, { number: id });
  return (
    <section
      aria-label={name}
      className="flex h-full flex-col overflow-hidden rounded-lg border-sm border-subtle bg-surface-1"
    >
      <OrgdeskWidgetHeader title={name}>
        {canArrange && (
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="ghost"
                  size="sm"
                  aria-label={t("od-dashboard-grid:example.more", { name })}
                  icon={<Icon icon={MoreHorizontalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              <OrgdeskMoveItems />
            </MenuContent>
          </Menu>
        )}
      </OrgdeskWidgetHeader>
      <div className="min-h-0 flex-1 px-3 pb-3 text-h4-semibold text-primary">
        {id === "notes" ? (
          <p className="text-body-xs-regular text-secondary">{t("od-dashboard-grid:example.notes_text")}</p>
        ) : (
          (BODIES[id] ?? id)
        )}
      </div>
    </section>
  );
};

/** For trying the grid by hand. No page links here. */
export default function DashboardGridPage() {
  const { t } = useTranslation();
  const [widgets, setWidgets] = useState(FEW);
  const [canEdit, setCanEdit] = useState(true);
  const [count, setCount] = useState(0);
  // "Export PDF" needs a real dashboard until the dashboard page (TK-302) mounts it.
  const [dashboardId, setDashboardId] = useState("");
  const title = t("od-dashboard-grid:example.title");
  const renderWidget = useCallback((id: string) => <Example id={id} />, []);

  return (
    <>
      <PageHead title={title} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={title}
                      icon={<DashboardsOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                />
              </Breadcrumbs>
            </Header.LeftItem>
            <Header.RightItem className="max-md:hidden">
              <label className="flex items-center gap-2 text-body-xs-regular text-secondary">
                {t("od-dashboard-grid:example.arrange")}
                <Switch size="sm" checked={canEdit} onCheckedChange={setCanEdit} />
              </label>
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t("od-dashboard-grid:example.many")}
                onClick={() => setWidgets(many)}
              />
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                icon={<Icon icon={AddOutline} />}
                label={t("od-dashboard-grid:example.add")}
                onClick={() => setWidgets(add)}
              />
              <div className="w-40">
                <Input
                  size="md"
                  type="text"
                  dir="ltr"
                  aria-label={t("od-dashboard-pdf:try_it")}
                  title={t("od-dashboard-pdf:try_it_hint")}
                  placeholder={t("od-dashboard-pdf:try_it")}
                  value={dashboardId}
                  onChange={(event) => setDashboardId(event.target.value.trim())}
                />
              </div>
              {AN_ID.test(dashboardId) && <OrgdeskExportPdf dashboardId={dashboardId} name={title} />}
            </Header.RightItem>
          </Header>
        }
      />
      <div className="assistant-room vertical-scrollbar scrollbar-md h-full overflow-y-auto bg-layer-1 p-4">
        <p className="pb-3 text-body-xs-regular text-tertiary">
          {t("od-dashboard-grid:example.about")} {t("od-dashboard-grid:example.changes", { count })}
        </p>
        <OrgdeskDashboardGrid
          widgets={widgets}
          canEdit={canEdit}
          onChange={(changed) => {
            setWidgets(changed);
            setCount((before) => before + 1);
          }}
          renderWidget={renderWidget}
        />
      </div>
    </>
  );
}
