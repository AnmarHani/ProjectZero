// SPDX-License-Identifier: AGPL-3.0-only

import { Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { useTranslation } from "@plane/i18n";
import { UnderlineTabLink } from "@/components/navigation/underline-tab-link";
import { useManagesRules } from "./navigation";

const PAGES = [
  { key: "rules", label: "pz-automation:title", path: "" },
  { key: "connections", label: "pz-automation:connections.title", path: "connections/" },
  { key: "repeating", label: "pz-templates:repeat.section_title", path: "repeating/" },
] as const;

/** Between the automations, their accounts at other services and the repeating work. Whoever may not manage automations
 *  has only the last page. */
export function AutomationTabs({
  workspaceSlug,
  current,
}: {
  workspaceSlug: string;
  current: (typeof PAGES)[number]["key"];
}) {
  const { t } = useTranslation();
  if (!useManagesRules()) return null;
  return (
    <Tabs variant="underline" value={current}>
      <TabsList aria-label={t("pz-automation:title")}>
        {PAGES.map(({ key, label, path }) => (
          <UnderlineTabLink key={key} value={key} label={t(label)} to={`/${workspaceSlug}/automations/${path}`} />
        ))}
      </TabsList>
    </Tabs>
  );
}
