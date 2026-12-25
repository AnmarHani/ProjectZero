// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import type { TField } from "@/projectzero/fields/types";
import { label } from "@/projectzero/i18n/label";
import type { TPayload } from "@/projectzero/services/template.service";
import { DateRuleControl } from "../dates/date-rule-control";
import { RuleInput } from "../editor/rule-input";
import { nameOf } from "../editor/variable-menu";
import { fits, variableTypeFor } from "./fits";
import type { TBinding } from "./fits";

type Props = {
  doc: TPayload;
  n: number;
  field: TField;
  binding?: TBinding;
  projectId: string;
  disabled: boolean;
  onChange: (binding?: TBinding) => void;
  onMake: () => void;
};

type Source = "value" | "variable" | "rule";
export function FieldSource({ doc, n, field, binding, disabled, onChange, onMake, projectId }: Props) {
  const { t, currentLocale } = useTranslation();
  const name = label(field.name, currentLocale);
  const [empty, setEmpty] = useState<Source>("value");
  const mode = binding ? ("var" in binding ? "variable" : "rule" in binding ? "rule" : "value") : empty;
  const type = variableTypeFor(field);
  const variables = doc.variables.filter((one) =>
    fits(one.type, field.type, { field: field.config.currency, variable: one.currency })
  );
  const hasRule = type === "number" || type === "money" || type === "date";
  const copy = (key: string) => t("pz-templates:fields." + key);
  const options = ["value", ...(type ? ["variable"] : []), ...(hasRule ? ["rule"] : [])];
  const rule = binding && "rule" in binding ? binding.rule : "";
  const key = binding && "var" in binding ? binding.var : "";
  const changeRule = (text: string) => onChange(text.trim() ? { rule: text } : undefined);
  return (
    <div className="flex min-w-0 flex-col items-start gap-1.5">
      {options.length > 1 && (
        <div
          role="group"
          aria-label={t("pz-templates:fields.source", { name })}
          className="flex max-w-full flex-wrap rounded-sm bg-layer-2 p-0.5"
        >
          {options.map((source) => (
            <button
              key={source}
              type="button"
              aria-pressed={mode === source}
              className="rounded-sm px-2 py-1 text-body-xs-medium text-secondary aria-pressed:bg-surface-1 aria-pressed:text-primary"
              disabled={disabled}
              onClick={() => {
                if (mode === source) return;
                setEmpty(source as Source);
                if (binding) onChange();
              }}
            >
              {copy(source)}
            </button>
          ))}
        </div>
      )}
      <div className="w-full min-w-0">
        {mode === "value" && (
          <FieldInput
            compact
            field={field}
            projectId={projectId}
            disabled={disabled}
            value={binding && "value" in binding ? binding.value : null}
            onChange={(value) =>
              onChange(value == null || value === "" || (Array.isArray(value) && !value.length) ? undefined : { value })
            }
          />
        )}
        {mode === "variable" && (
          <SelectField
            size="md"
            aria-label={t("pz-templates:fields.variable_for", { name })}
            disabled={disabled || !variables.length}
            value={key}
            placeholder={copy(variables.length ? "choose_variable" : "no_variables")}
            options={variables.map((one) => ({ value: one.key, label: nameOf(one, currentLocale) }))}
            onValueChange={(value) => value && onChange({ var: value })}
          />
        )}
        {key && !variables.some((one) => one.key === key) && (
          <p role="alert" className="text-body-xs-regular text-danger-primary">
            {copy("wrong_variable")}
          </p>
        )}
        {mode === "rule" &&
          (type === "date" ? (
            <DateRuleControl label={name} doc={doc} item={n} value={rule} onChange={changeRule} disabled={disabled} />
          ) : (
            <RuleInput
              label={name}
              doc={doc}
              wants="any"
              value={rule}
              onChange={changeRule}
              disabled={disabled}
              emptyText={copy("type_rule")}
              placeholder={t("pz-templates:fields.example", { example: "{{amount}} * 0.1" })}
            />
          ))}
      </div>
      {!binding && field.required && <span className="text-body-xs-regular text-secondary">{copy("when_used")}</span>}
      {!disabled && !binding && type && (field.required || mode === "variable") && (
        <Button
          variant="ghost"
          size="sm"
          stretch="auto"
          label={copy("make")}
          onClick={() => {
            setEmpty("variable");
            onMake();
          }}
        />
      )}
      {!disabled && binding && (
        <Button
          variant="ghost"
          size="sm"
          stretch="auto"
          label={copy("clear")}
          onClick={() => {
            setEmpty("value");
            onChange();
          }}
        />
      )}
    </div>
  );
}
