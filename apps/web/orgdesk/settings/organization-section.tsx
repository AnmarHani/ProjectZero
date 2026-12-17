// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import useSWR from "swr";
import { useFilter } from "@makeplane/propel/components/combobox";
import { ComboboxField } from "@makeplane/propel/components/combobox-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { setToast } from "@plane/blocks/toast";
import { SUPPORTED_LANGUAGES, useTranslation } from "@plane/i18n";
import { TimezoneSelect } from "@/components/global/timezone-select";
import { SettingsControlItem } from "@/components/settings/control-item";
import { SettingsHeading } from "@/components/settings/heading";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { orgSettingsService } from "@/orgdesk/services/org-settings.service";
import type { TOrgSettings } from "@/orgdesk/services/org-settings.service";
import { useAccess } from "@/orgdesk/store/use-access";

/** Language, time zone and currency of the organization. A choice is saved at once, as in Plane's preferences. */
export function OrganizationSection() {
  const { t, currentLocale } = useTranslation();
  const { contains } = useFilter();
  const { me } = useAccess();
  const { data: settings, mutate } = useSWR("od-org-settings", orgSettingsService.load);

  const currencies = useMemo(() => {
    const names = new Intl.DisplayNames(currentLocale, { type: "currency" });
    return Intl.supportedValuesOf("currency").map((code) => ({ code, label: `${code} · ${names.of(code)}` }));
  }, [currentLocale]);

  if (!settings) return null;
  const disabled = !me?.general_editable;

  const change = async (values: Partial<TOrgSettings>) => {
    try {
      await mutate(orgSettingsService.change(values), {
        optimisticData: { ...settings, ...values },
        revalidate: false,
      });
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({ type: "error", title: t("od-settings:not_saved"), message: message || t("od-settings:try_again") });
    }
  };

  return (
    <section className="flex flex-col gap-y-1">
      <SettingsHeading variant="h6" title={t("od-settings:organization.title")} className="pb-2" />
      <SettingsControlItem
        title={t("language")}
        description={t("od-settings:organization.language")}
        control={
          <SelectField<string>
            aria-label={t("language")}
            size="md"
            width="fit"
            options={SUPPORTED_LANGUAGES}
            value={settings.default_locale}
            onValueChange={(value) => value && void change({ default_locale: value as TOrgSettings["default_locale"] })}
            disabled={disabled}
          />
        }
      />
      <SettingsControlItem
        title={t("timezone")}
        description={t("od-settings:organization.timezone")}
        control={
          <TimezoneSelect
            value={settings.timezone}
            onChange={(timezone) => void change({ timezone })}
            label={t("timezone")}
            size="md"
            width="fit"
            className="max-w-72 [&_button]:max-w-full"
            disabled={disabled}
          />
        }
      />
      <SettingsControlItem
        title={t("od-settings:organization.currency")}
        description={t("od-settings:organization.currency_about")}
        control={
          <div className="max-w-72 [&_button]:max-w-full">
            <ComboboxField<string, (typeof currencies)[number]>
              aria-label={t("od-settings:organization.currency")}
              size="md"
              width="fit"
              items={currencies}
              value={settings.currency}
              onValueChange={(currency) => currency && void change({ currency })}
              getItemValue={({ code }) => code}
              getItemLabel={({ label }) => label}
              filter={({ label }, query) => contains(label, query)}
              empty={t("common.search.no_matches_found")}
              searchLabel={t("common.search.label")}
              disabled={disabled}
            />
          </div>
        }
      />
    </section>
  );
}
