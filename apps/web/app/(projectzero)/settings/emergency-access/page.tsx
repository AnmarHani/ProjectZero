// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams } from "next/navigation";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { SettingsHeading } from "@/components/settings/heading";
import { DeleteRequestForm } from "@/projectzero/emergency/delete-request-form";
import { EmergencyDialog } from "@/projectzero/emergency/emergency-dialog";
import { OpenItemForm } from "@/projectzero/emergency/open-item-form";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";
import { useSettingsPages } from "@/projectzero/settings/pages";
import { useAccess } from "@/projectzero/store/use-access";

export default function EmergencyAccessPage() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { can } = useAccess();
  const { canOpen } = useSettingsPages(workspaceSlug?.toString());
  const title = t(WORKSPACE_SETTINGS["emergency-access"].i18n_label);
  const log = WORKSPACE_SETTINGS["audit-log"];
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="emergency-access" />}>
      <PageHead title={title} />
      <div className="flex flex-col gap-6">
        <SettingsHeading title={title} description={t("pz-emergency:page.about")} />
        <OpenItemForm />
        <p className="text-body-xs-regular text-tertiary">
          {t("pz-emergency:page.recorded")}{" "}
          {canOpen(log) && (
            <Link
              className="rounded-sm text-accent-primary underline focus-visible:ring-2 focus-visible:ring-accent-strong"
              href={`/${workspaceSlug}${log.href}/`}
            >
              {t("pz-emergency:page.open_log")}
            </Link>
          )}
        </p>
        {can("org.access.manage") && (
          <section className="flex flex-col gap-4 border-t border-subtle pt-6">
            <SettingsHeading
              title={t("pz-emergency:delete.title")}
              description={t("pz-emergency:delete.about")}
              variant="h6"
            />
            <DeleteRequestForm />
          </section>
        )}
      </div>
      <EmergencyDialog />
    </SettingsContentWrapper>
  );
}
