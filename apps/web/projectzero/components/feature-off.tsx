// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useParams, useRouter } from "next/navigation";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { EUserProjectRoles } from "@plane/types";
import { useUserPermissions } from "@/hooks/store/user";

const SETTINGS = { cycle: "cycles", module: "modules", view: "views", page: "pages", intake: "intake" } as const;

/** In place of the page of something that the project does not use. Whoever may switch it on finds the way there. */
export const FeatureOff = observer(function FeatureOff({ feature }: { feature: keyof typeof SETTINGS }) {
  const { t } = useTranslation();
  const router = useRouter();
  const { workspaceSlug, projectId } = useParams();
  const { allowPermissions } = useUserPermissions();
  const maySwitch = allowPermissions([EUserProjectRoles.ADMIN], EUserPermissionsLevel.PROJECT);
  return (
    <div className="flex size-full items-center justify-center">
      <EmptyStateDetailed
        assetKey={feature}
        title={t("pz-shell:feature_off.title", { feature })}
        description={t(maySwitch ? "pz-shell:feature_off.may_switch" : "pz-shell:feature_off.ask")}
        actions={
          maySwitch
            ? [
                {
                  label: t("pz-shell:feature_off.open"),
                  variant: "primary",
                  onClick: () =>
                    router.push(`/${workspaceSlug}/settings/projects/${projectId}/features/${SETTINGS[feature]}`),
                },
              ]
            : undefined
        }
      />
    </div>
  );
});
