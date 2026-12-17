// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { GrantsTable } from "./grants-table";
import { useProjectAccess } from "./use-project-access";

type Props = { workspaceSlug: string; projectId: string };

/** The groups and departments with a role in the project, below Plane's table of people. */
export const OrgdeskAudienceRows = observer(function OrgdeskAudienceRows({ workspaceSlug, projectId }: Props) {
  const { t } = useTranslation();
  const { audiences, reload } = useProjectAccess(workspaceSlug, projectId);
  if (!audiences?.length) return null;
  return (
    <section className="flex flex-col gap-3 pt-8" aria-label={t("od-access:project.groups")}>
      <SettingsHeading
        variant="h6"
        title={t("od-access:project.groups")}
        description={t("od-access:project.groups_about")}
      />
      <GrantsTable grants={audiences} onChanged={reload} />
    </section>
  );
});
