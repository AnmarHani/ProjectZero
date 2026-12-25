// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { Switch } from "@makeplane/propel/components/switch";
import { useTranslation } from "@plane/i18n";
import { SettingsControlItem } from "@/components/settings/control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { formService } from "./form.service";
import { useRefusal } from "./use-forms";

/** Whether forms may be open to people without an account. Those that are fall back to people with one. */
export function PublicForms() {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const { data, mutate } = useSWR("pz-public-forms", formService.allowsPublic);
  if (!data) return null;
  const change = async (isAllowed: boolean) => {
    try {
      await mutate(formService.allowPublic(isAllowed), {
        optimisticData: { public_forms: isAllowed },
        revalidate: false,
      });
    } catch (error) {
      refuse(error);
    }
  };
  return (
    <section className="flex flex-col gap-y-1">
      <SettingsHeading variant="h6" title={t("pz-questionnaires:title")} className="pb-2" />
      <SettingsControlItem
        title={t("pz-questionnaires:public.title")}
        description={t(`pz-questionnaires:public.${data.public_forms ? "on" : "off"}`)}
        control={
          <Switch
            size="sm"
            aria-label={t("pz-questionnaires:public.title")}
            checked={data.public_forms}
            onCheckedChange={(isAllowed: boolean) => void change(isAllowed)}
          />
        }
      />
    </section>
  );
}
