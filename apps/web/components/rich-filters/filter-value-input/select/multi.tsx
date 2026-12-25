/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React, { useState, useEffect, useMemo } from "react";
import { observer } from "mobx-react";
// plane imports
import type {
  SingleOrArray,
  IFilterOption,
  TFilterProperty,
  TMultiSelectFilterFieldConfig,
  TFilterConditionNodeForDisplay,
} from "@plane/types";
import { useTranslation } from "@plane/i18n";
import { Select } from "@plane/blocks/select";
import { cn, toFilterArray, getFilterValueLength } from "@plane/utils";
import { useLabel } from "@/hooks/store/use-label"; // PROJECTZERO-PATCH(W20)
import { useProjectState } from "@/hooks/store/use-project-state"; // PROJECTZERO-PATCH(W20)
import { labelSearchText, stateSearchText } from "@/projectzero/i18n/state-name"; // PROJECTZERO-PATCH(W20)
// local imports
import { SelectedOptionsDisplay } from "./selected-options-display";
import { loadOptions } from "./shared";

type TMultiSelectFilterValueInputProps<P extends TFilterProperty> = {
  config: TMultiSelectFilterFieldConfig<string>;
  condition: TFilterConditionNodeForDisplay<P, string>;
  isDisabled?: boolean;
  label: string;
  onChange: (values: SingleOrArray<string>) => void;
};

export const MultiSelectFilterValueInput = observer(function MultiSelectFilterValueInput<P extends TFilterProperty>(
  props: TMultiSelectFilterValueInputProps<P>
) {
  const { config, condition, isDisabled, label: filterLabel, onChange } = props;
  // plane hooks
  const { t } = useTranslation();
  const { getStateById } = useProjectState(); // PROJECTZERO-PATCH(W20)
  const { getLabelById } = useLabel(); // PROJECTZERO-PATCH(W20)
  // states
  const [options, setOptions] = useState<IFilterOption<string>[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  // derived values
  const selectedValues = useMemo(() => toFilterArray(condition.value).map(String), [condition.value]);

  useEffect(() => {
    loadOptions({ config, setOptions, setLoading });
  }, [config]);

  // PROJECTZERO-PATCH(W20)
  const searchText = ({ value, label }: IFilterOption<string>) => {
    const state = getStateById(value);
    return state ? stateSearchText(state) : labelSearchText(getLabelById(value) ?? { name: label });
  };

  const handleSelectChange = (values: string[]) => {
    onChange(values);
  };

  return (
    <Select<IFilterOption<string>>
      multiple
      getValues={() => options}
      valueIds={selectedValues}
      // Ruling 46: a value whose option has not loaded yet survives `onChange` as a stand-in.
      getOptionPlaceholder={(id) => ({ id, label: id, value: id })}
      onChange={handleSelectChange}
      getOptionValue={(option) => option.value}
      getOptionLabel={(option) => option.label}
      getOptionSearchText={(option) => searchText(option)} // PROJECTZERO-PATCH(W20)
      getOptionIcon={(option) =>
        option.icon ? <span className={cn("shrink-0", option.iconClassName)}>{option.icon}</span> : undefined
      }
      getOptionDescription={(option) => option.description}
      getOptionDisabled={(option) => !!option.disabled}
      disabled={isDisabled}
      placeholder={filterLabel}
      emptyMessage={loading ? t("common.loading") : undefined}
      defaultOpen={getFilterValueLength(condition.value) === 0}
    >
      {/* A pill segment of the condition, like the operator segment beside it. */}
      <Select.Trigger variant="pill-lg" appendIcon={null} className="max-w-none text-body-xs-regular">
        <SelectedOptionsDisplay<string> selectedValue={condition.value} options={options} />
      </Select.Trigger>
    </Select>
  );
});
