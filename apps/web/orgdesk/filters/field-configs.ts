// SPDX-License-Identifier: AGPL-3.0-only

import { createElement } from "react";
import type { ReactNode } from "react";
import type { IUserLite, TFilterConfig, TSupportedOperators, TWorkItemFilterProperty } from "@plane/types";
import { COLLECTION_OPERATOR, CORE_OPERATORS, EQUALITY_OPERATOR } from "@plane/types";
import {
  createFilterConfig,
  createOperatorConfigEntry,
  getMemberMultiSelectConfig,
  getMultiSelectConfig,
  getSingleSelectConfig,
  getSupportedDateOperators,
} from "@plane/utils";
import { fieldKeyOf, isFieldKey } from "@/orgdesk/components/field-columns/keys";
import { FIELD_ICONS } from "@/orgdesk/fields/icons";
import type { TField, TFieldOption } from "@/orgdesk/fields/types";
import ar from "@/orgdesk/i18n/ar/filters.json";
import en from "@/orgdesk/i18n/en/filters.json";
import { label } from "@/orgdesk/i18n/label";

export type TFieldFilterConfigOptions = {
  allowedOperators?: Set<TSupportedOperators>;
  getMemberIcon?: (member: IUserLite) => ReactNode;
};

const DEFAULT_ALLOWED_OPERATORS = new Set<TSupportedOperators>(Object.values(CORE_OPERATORS));

const colorDot = (color: string) =>
  color
    ? createElement("span", {
        className: "flex size-2.5 shrink-0 rounded-full",
        style: { backgroundColor: color },
      })
    : undefined;

/**
 * Filter chip configs for custom fields supported by Plane's filter row (`dropdown`, `labels`, `person`, `checkbox`,
 * `date`, `datetime`). Other types are offered in the Advanced panel instead.
 */
export function fieldFilterConfigs(
  fields: TField[],
  members: IUserLite[],
  locale: string,
  options?: TFieldFilterConfigOptions
): TFilterConfig<TWorkItemFilterProperty>[] {
  const allowedOperators = options?.allowedOperators ?? DEFAULT_ALLOWED_OPERATORS;
  const texts = locale === "ar" ? ar : en;
  const configs: TFilterConfig<TWorkItemFilterProperty>[] = [];

  for (const field of fields) {
    if (field.hidden_at) continue;
    const key = fieldKeyOf(field.id) as TWorkItemFilterProperty;
    const base = {
      label: label(field.name, locale),
      isEnabled: true,
      allowedOperators,
    };

    switch (field.type) {
      case "dropdown":
      case "labels": {
        const activeOptions = field.options.filter((option) => !option.archived);
        configs.push(
          createFilterConfig<TWorkItemFilterProperty>({
            id: key,
            label: base.label,
            icon: FIELD_ICONS[field.type],
            isEnabled: true,
            supportedOperatorConfigsMap: new Map([
              createOperatorConfigEntry(COLLECTION_OPERATOR.IN, base, (updatedParams) =>
                getMultiSelectConfig<TFieldOption, string, string>(
                  {
                    items: activeOptions,
                    getId: (option) => option.id,
                    getLabel: (option) => label(option.label, locale),
                    getValue: (option) => option.id,
                    getIconData: (option) => option.color,
                  },
                  { singleValueOperator: EQUALITY_OPERATOR.EXACT, ...updatedParams },
                  { getOptionIcon: colorDot }
                )
              ),
            ]),
          })
        );
        break;
      }
      case "person":
        configs.push(
          createFilterConfig<TWorkItemFilterProperty>({
            id: key,
            label: base.label,
            icon: FIELD_ICONS.person,
            isEnabled: true,
            supportedOperatorConfigsMap: new Map([
              createOperatorConfigEntry(COLLECTION_OPERATOR.IN, { ...base, members }, (updatedParams) =>
                getMemberMultiSelectConfig(
                  { ...updatedParams, members, getOptionIcon: options?.getMemberIcon },
                  EQUALITY_OPERATOR.EXACT
                )
              ),
            ]),
          })
        );
        break;
      case "checkbox": {
        const choices = [
          { id: "true", label: texts.yes, value: "true" },
          { id: "false", label: texts.no, value: "false" },
        ];
        configs.push(
          createFilterConfig<TWorkItemFilterProperty>({
            id: key,
            label: base.label,
            icon: FIELD_ICONS.checkbox,
            isEnabled: true,
            supportedOperatorConfigsMap: new Map([
              createOperatorConfigEntry(EQUALITY_OPERATOR.EXACT, base, () =>
                getSingleSelectConfig<(typeof choices)[number], string>(
                  {
                    items: choices,
                    getId: (choice) => choice.id,
                    getLabel: (choice) => choice.label,
                    getValue: (choice) => choice.value,
                  },
                  { isOperatorEnabled: allowedOperators.has(EQUALITY_OPERATOR.EXACT) }
                )
              ),
            ]),
          })
        );
        break;
      }
      case "date":
      case "datetime":
        configs.push(
          createFilterConfig<TWorkItemFilterProperty>({
            id: key,
            label: base.label,
            icon: FIELD_ICONS[field.type],
            isEnabled: true,
            allowMultipleFilters: true,
            supportedOperatorConfigsMap: getSupportedDateOperators(base),
          })
        );
        break;
      default:
        break;
    }
  }

  return configs;
}

/** Whether a filter condition names a custom field that is absent or disabled for the signed-in person. */
export const isHiddenFieldCondition = (
  property: string,
  getConfig: (property: string) => { isEnabled: boolean } | undefined
): boolean => {
  if (!isFieldKey(property)) return false;
  const config = getConfig(property);
  return !config || !config.isEnabled;
};
