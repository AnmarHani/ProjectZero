// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ReactNode } from "react";
import { Tab, Tabs, TabsList, TabsPanel } from "@makeplane/propel/components/tabs";
import { useTranslation } from "@plane/i18n";
import type { Props } from "./controls";
import { CyclesTab } from "./cycles-tab";
import { ModulesTab } from "./modules-tab";
import { StatesTab } from "./states-tab";
import { LabelsTab } from "./labels-tab";
import { ViewsTab } from "./views-tab";
import { SettingsTab } from "./settings-tab";
import { projectTabs } from "./draft";
import type { ProjectTab } from "./draft";

type TabsProps = Props & { tab: ProjectTab; onSelect: (tab: ProjectTab) => void; children: ReactNode };

const sections = {
  cycles: CyclesTab,
  modules: ModulesTab,
  states: StatesTab,
  labels: LabelsTab,
  views: ViewsTab,
  settings: SettingsTab,
};

export function ProjectTabs({ tab, onSelect, children, ...props }: TabsProps) {
  const { t } = useTranslation();
  if (props.doc.kind !== "project") return children;
  const Section = tab === "items" ? null : sections[tab];
  return (
    <Tabs variant="underline" value={tab} onValueChange={(key) => onSelect(key as ProjectTab)}>
      <div className="max-w-full overflow-x-auto">
        <TabsList aria-label={t("pz-templates:project_editor.heading")}>
          {projectTabs.map((key) => (
            <Tab key={key} value={key} label={t("pz-templates:project_editor.tabs." + key)} />
          ))}
        </TabsList>
      </div>
      <TabsPanel value={tab} key={tab}>
        <div id="pz-project-tab" tabIndex={-1} className="@container flex min-w-0 flex-col gap-3 pt-3">
          {props.doc.project?.kind === "list" && (tab === "settings" || tab === "cycles" || tab === "modules") && (
            <p className="rounded-md bg-layer-1 p-3 text-body-sm-regular text-secondary">
              {t("pz-templates:project_editor.list_hint")}
            </p>
          )}
          {Section ? <Section {...props} /> : children}
        </div>
      </TabsPanel>
    </Tabs>
  );
}
