// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSearchParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { DashboardsOutline, GridOutline, ListOutline, SearchOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import useLocalStorage from "@/hooks/use-local-storage";
import { DirectoryProjectPicker } from "@/projectzero/components/directory-project-picker";
import { AiDraft } from "./ai-draft-button";
import { DashboardLibrary } from "./library";
import type { TDashboardsTab, TLibraryView } from "./places";
import { StartDialog } from "./start-dialog";

const VIEWS = { cards: GridOutline, list: ListOutline };
const TABS: TDashboardsTab[] = ["all", "mine", "shared", "ready-made"];

export function ProjectZeroDashboardsPage({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((key) => key === params.get("tab")) ?? "all";
  const project = params.get("project") || null;
  const query = params.get("q") ?? "";
  const { storedValue, setValue: setView } = useLocalStorage<TLibraryView>("pz-dashboards-view", "cards");
  const view = storedValue ?? "cards";
  const isGrouped = params.get("group") === "project" && tab !== "ready-made" && !project;
  const update = (values: Record<string, string | null>, replace = false) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(values)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next, { replace, preventScrollReset: true });
  };
  const [creating, setCreating] = useState<"start" | "describe" | null>(null);
  const start = () => setCreating("start");
  const title = t("pz-dashboards:title");
  const search = t("pz-dashboards:directory.search");
  return (
    <>
      <PageHead title={title} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem className="min-w-0">
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={title}
                      icon={<DashboardsOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                  isLast
                />
              </Breadcrumbs>
            </Header.LeftItem>
            <Header.RightItem>
              <Button variant="primary" size="md" stretch="auto" label={t("pz-dashboards:new")} onClick={start} />
            </Header.RightItem>
          </Header>
        }
      />
      <div className="flex h-full w-full flex-col overflow-hidden">
        <div className="shrink-0 overflow-x-auto border-b border-subtle px-page-x">
          <Tabs
            variant="underline"
            value={tab}
            onValueChange={(key) => update({ tab: key === "all" ? null : String(key) })}
          >
            <TabsList aria-label={t("pz-dashboards:tabs.label")}>
              {TABS.map((key) => (
                <Tab
                  key={key}
                  value={key}
                  label={t(`pz-dashboards:tabs.${key === "ready-made" ? "ready_made" : key}`)}
                />
              ))}
            </TabsList>
          </Tabs>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-subtle px-page-x py-3">
          <label className="flex h-8 min-w-32 flex-1 items-center gap-2 rounded-md border border-subtle px-2 focus-within:border-accent-strong sm:w-64 sm:flex-none">
            <SearchOutline className="size-4 shrink-0 text-tertiary" />
            <input
              type="search"
              className="min-w-0 flex-1 bg-transparent text-body-sm-regular text-primary outline-none"
              placeholder={search}
              aria-label={search}
              value={query}
              onChange={(event) => update({ q: event.target.value }, true)}
            />
          </label>
          {tab !== "ready-made" && (
            <div className="min-w-32 flex-1 sm:max-w-60">
              <DirectoryProjectPicker value={project} onChange={(value) => update({ project: value })} />
            </div>
          )}
          <div className="ms-auto flex items-center gap-2">
            {tab !== "ready-made" && !project && (
              <Button
                variant={isGrouped ? "primary" : "ghost"}
                size="md"
                stretch="auto"
                aria-pressed={isGrouped}
                label={t("pz-dashboards:directory.group")}
                onClick={() => update({ group: isGrouped ? null : "project" })}
              />
            )}
            <div
              role="group"
              aria-label={t("pz-dashboards:library.view")}
              className="flex rounded-md border border-subtle p-0.5"
            >
              {(["cards", "list"] as const).map((key) => (
                <IconButton
                  key={key}
                  variant={view === key ? "secondary" : "ghost"}
                  size="sm"
                  aria-pressed={view === key}
                  aria-label={t(`pz-dashboards:library.views.${key}`)}
                  icon={<Icon icon={VIEWS[key]} />}
                  onClick={() => setView(key)}
                />
              ))}
            </div>
          </div>
        </div>
        <ContentWrapper>
          <DashboardLibrary
            tab={tab}
            view={view}
            workspaceSlug={workspaceSlug}
            onCreate={start}
            project={tab === "ready-made" ? null : project}
            query={query}
            isGrouped={isGrouped}
            onClear={() => update({ q: null, project: null })}
          />
        </ContentWrapper>
      </div>
      {creating === "start" && (
        <StartDialog
          workspaceSlug={workspaceSlug}
          onDescribe={() => setCreating("describe")}
          onClose={() => setCreating(null)}
        />
      )}
      {creating === "describe" && <AiDraft target={{ workspaceSlug, project }} onClose={() => setCreating(null)} />}
    </>
  );
}
