// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { PublicForms } from "@/projectzero/forms/public-switch";
import { useAccess } from "@/projectzero/store/use-access";
import { BrandingSection } from "./branding-form";
import { OrganizationSection } from "./organization-section";
import { WorkingDaysSection } from "./working-days-section";

/** The "General" page, in place of Plane's form for the name, picture and size of a workspace. */
export const GeneralSettings = observer(function GeneralSettings() {
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const { me } = useAccess();
  if (!currentWorkspace || !me) return null;

  return (
    <div className="flex flex-col gap-12">
      {me.general_editable ? (
        <BrandingSection workspace={currentWorkspace} />
      ) : (
        <InputField
          size="lg"
          orientation="vertical"
          label={t("pz-branding:name")}
          value={currentWorkspace.name}
          readOnly
          disabled
        />
      )}
      <OrganizationSection />
      <WorkingDaysSection />
      {me.general_editable && <PublicForms />}
    </div>
  );
});
