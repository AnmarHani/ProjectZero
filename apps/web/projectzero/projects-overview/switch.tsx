// SPDX-License-Identifier: AGPL-3.0-only

import { useParams } from "react-router";
import { Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { useTranslation } from "@plane/i18n";
import { UnderlineTabLink } from "@/components/navigation/underline-tab-link";

const PAGES = [
  { key: "projects", label: "pz-projects-overview:tab.projects", path: "" },
  { key: "overview", label: "pz-projects-overview:tab.overview", path: "overview/" },
] as const;

/** Between the cards of all projects and how each of them is doing. */
export function ProjectsSwitch({ current }: { current: (typeof PAGES)[number]["key"] }) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  return (
    // Lower, so that the names stand level with the title and the line on the edge of the header.
    <div className="relative top-1.25">
      <Tabs variant="underline" value={current}>
        <TabsList aria-label={t("pz-shell:navigation.all_projects")}>
          {PAGES.map(({ key, label, path }) => (
            <UnderlineTabLink key={key} value={key} label={t(label)} to={`/${workspaceSlug}/projects/${path}`} />
          ))}
        </TabsList>
      </Tabs>
    </div>
  );
}
