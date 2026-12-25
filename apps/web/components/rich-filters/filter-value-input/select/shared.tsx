/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import type { TSupportedFilterFieldConfigs, IFilterOption, TFilterValue } from "@plane/types";
import { translateLiteral } from "@/projectzero/i18n/literal"; // PROJECTZERO-PATCH(W20)

type TLoadOptionsProps<V extends TFilterValue> = {
  config: TSupportedFilterFieldConfigs<V>;
  setOptions: (options: IFilterOption<V>[]) => void;
  setLoading?: (loading: boolean) => void;
};

// PROJECTZERO-PATCH(W20): the state groups and priorities are Plane's words, the rest are names with an ID as the value
const isPlanesWord = (value: TFilterValue) => typeof value === "string" && /^[a-z]+$/.test(value);

export const loadOptions = async <V extends TFilterValue>(props: TLoadOptionsProps<V>) => {
  const { config, setOptions, setLoading } = props;

  // if the config has a getOptions function, load the options
  if ("getOptions" in config && typeof config.getOptions === "function") {
    setLoading?.(true);
    try {
      const result = await config.getOptions();
      // PROJECTZERO-PATCH(W20)
      setOptions(
        result.map((option) =>
          isPlanesWord(option.value) ? Object.assign({}, option, { label: translateLiteral(option.label) }) : option
        )
      );
    } catch (error) {
      console.error("Failed to load options:", error);
    } finally {
      setLoading?.(false);
    }
  }
};
