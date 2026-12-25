// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { useFilter } from "@makeplane/propel/components/combobox";
import { ComboboxField } from "@makeplane/propel/components/combobox-field";
import { useTranslation } from "@plane/i18n";

type TOption = { value: string; label: string };

type Props = {
  label: string;
  placeholder: string;
  options: TOption[];
  /** "" without one. */
  value: string;
  onChange: (value: string) => void;
  error?: ReactNode;
  disabled?: boolean;
};

/** One of a list that may be long, such as every project, so it can be searched. */
export function SearchSelect({ label, placeholder, options, value, onChange, error, disabled }: Props) {
  const { t } = useTranslation();
  const { contains } = useFilter();
  return (
    <ComboboxField<string, TOption>
      size="lg"
      label={label}
      placeholder={placeholder}
      items={options}
      value={value || null}
      onValueChange={(next) => next && onChange(next)}
      getItemValue={(option) => option.value}
      getItemLabel={(option) => option.label}
      filter={(option, query) => contains(option.label, query)}
      empty={t("common.search.no_matches_found")}
      searchLabel={t("common.search.label")}
      error={error}
      disabled={disabled}
    />
  );
}
