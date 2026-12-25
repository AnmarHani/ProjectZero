// SPDX-License-Identifier: AGPL-3.0-only

import { useFilter } from "@makeplane/propel/components/combobox";
import { ComboboxField } from "@makeplane/propel/components/combobox-field";
import { useTranslation } from "@plane/i18n";
import { useCurrencies } from "@/projectzero/i18n/currencies";
import type { TPanelProps } from "./type-panels";

export function CurrencyPanel({ config, onConfigChange, errors }: TPanelProps) {
  const { t } = useTranslation();
  const { contains } = useFilter();
  const currencies = useCurrencies();
  return (
    <ComboboxField<string, (typeof currencies)[number]>
      label={t("pz-field-settings:currency")}
      size="lg"
      items={currencies}
      value={config.currency ?? null}
      onValueChange={(currency) => currency && onConfigChange({ currency })}
      getItemValue={({ code }) => code}
      getItemLabel={({ label }) => label}
      filter={({ label }, query) => contains(label, query)}
      empty={t("common.search.no_matches_found")}
      searchLabel={t("common.search.label")}
      error={errors.config}
    />
  );
}
