// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { ListLayoutOutline, ProjectsOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";

/** The two ways to take work items out. The history below them lists both. */
export function ExportKinds({ exportProjects }: { exportProjects: () => void }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  return (
    <div className="flex flex-col gap-3">
      <SettingsBoxedControlItem
        icon={<Icon icon={ProjectsOutline} size="lg" tint="secondary" />}
        title={t("pz-exports:page.projects.title")}
        description={t("pz-exports:page.projects.about")}
        control={
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-exports:page.projects.action")}
            onClick={exportProjects}
          />
        }
      />
      <SettingsBoxedControlItem
        icon={<Icon icon={ListLayoutOutline} size="lg" tint="secondary" />}
        title={t("pz-exports:page.list.title")}
        description={t("pz-exports:page.list.about")}
        control={
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-exports:page.list.action")}
            nativeButton={false}
            render={<Link href={`/${workspaceSlug}/workspace-views/all-issues/`} />}
          />
        }
      />
    </div>
  );
}
