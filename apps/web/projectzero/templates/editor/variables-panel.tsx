// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Input } from "@makeplane/propel/components/input";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { AddOutline, ChevronDownOutline, ChevronUpOutline, DeleteOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { FillBar, ProposedIcon } from "@/projectzero/ai/fill-bar";
import { useFill } from "@/projectzero/ai/use-fill";
import type { TFill } from "@/projectzero/ai/use-fill";
import { NameFields } from "@/projectzero/components/name-fields";
import type { TPayload, TVariable, TVariableType } from "@/projectzero/services/template.service";
import { label } from "@/projectzero/i18n/label";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import { questionOf } from "../variables";
import { useCatalog } from "../fields/catalog";
import { addVariable, changeVariable, keyFor, moveVariable, removeVariable, usesOf } from "../draft";
import { variablePairs, putTranslation } from "./translation";
import { DateRuleControl } from "../dates/date-rule-control";

type TChange = (edit: (now: TPayload) => TPayload) => void;

const TYPES: TVariableType[] = ["text", "long_text", "number", "money", "date", "person", "choice", "yes_no"];

/** What a variable of another type keeps: its key, names, help and whether it is required. */
function retyped(variable: TVariable, type: TVariableType): TVariable {
  const { key, name, help, required } = variable;
  const next: TVariable = { key, name, type };
  if (help) next.help = help;
  if (required) next.required = required;
  if (type === "choice") next.options = variable.options ?? [];
  if (type === "money") next.currency = variable.currency ?? "SAR";
  return next;
}

type EditorProps = {
  fill: TFill;
  variable: TVariable;
  doc: TPayload;
  change: TChange;
  problems?: string[];
};

function VariableEditor({ fill, variable, doc, change, problems }: EditorProps) {
  const { t, currentLocale } = useTranslation();
  const { fields } = useCatalog();
  const choices = fields.filter((one) => one.type === "dropdown");
  const source = variable.options_from;
  const from = typeof source === "object" ? source.field : (source ?? "");
  const { key, type } = variable;
  const set = (part: Partial<TVariable>) => change((now) => changeVariable(now, key, part));
  const isUsed = usesOf(doc, key).length > 0;
  const names = { en: variable.name.en ?? "", ar: variable.name.ar ?? "" };
  const rename = (name: { en: string; ar: string }) => set({ name });

  const defaultInput = () => {
    const value = variable.default;
    if (source) return null;
    if (type === "date")
      return (
        <DateRuleControl
          label={t("pz-templates:editor.variable.default_date")}
          value={(value as { rule?: string } | undefined)?.rule ?? ""}
          onChange={(rule) => set({ default: rule.trim() ? { rule } : undefined })}
        />
      );
    if (type === "person")
      return (
        <CheckboxField
          size="lg"
          label={t("pz-templates:editor.variable.default_creator")}
          checked={!!value}
          onCheckedChange={(checked) => set({ default: checked ? { role: "creator" } : undefined })}
        />
      );
    if (type === "yes_no" || type === "choice")
      return (
        <SelectField
          size="lg"
          label={t("pz-templates:editor.variable.default")}
          value={value === undefined ? "" : String(value)}
          onValueChange={(next) => {
            if (!next) set({ default: undefined });
            else set({ default: type === "yes_no" ? next === "true" : next });
          }}
          options={[
            { value: "", label: t("pz-templates:editor.variable.no_default") },
            ...(type === "yes_no"
              ? [
                  { value: "true", label: t("pz-templates:editor.variable.yes") },
                  { value: "false", label: t("pz-templates:editor.variable.no") },
                ]
              : (variable.options ?? []).map((option) => ({
                  value: option.key,
                  label: option.name.en || option.name.ar || option.key,
                }))),
          ]}
        />
      );
    const title = t("pz-templates:editor.variable.default");
    return (
      <FieldInput
        question={questionOf(
          { ...variable, key: "default-" + key, name: { en: title, ar: title }, required: false, help: undefined },
          (option) => t(option)
        )}
        value={value == null ? null : String(value)}
        onChange={(next) => set({ default: next ?? undefined })}
      />
    );
  };

  const options = variable.options ?? [];
  const setOptions = (next: NonNullable<TVariable["options"]>) => set({ options: next });

  return (
    <div className="flex flex-col gap-3 px-1 pt-2 pb-4">
      <NameFields proposed={fill.proposedOf(key + ".name")} value={names} onChange={rename} />
      <InputField
        size="lg"
        orientation="vertical"
        type="text"
        dir="ltr"
        label={t("pz-templates:editor.variable.key")}
        hint={
          isUsed
            ? t("pz-templates:editor.variable.key_in_use")
            : t("pz-templates:editor.variable.key_about", { example: `{{${key}}}` })
        }
        value={key}
        readOnly
      />
      <SelectField
        size="lg"
        label={t("pz-templates:editor.variable.type")}
        value={type}
        onValueChange={(next) =>
          next &&
          change((now) => ({
            ...now,
            variables: now.variables.map((one) => (one.key === key ? retyped(one, next as TVariableType) : one)),
          }))
        }
        options={TYPES.map((one) => ({ value: one, label: t(`pz-templates:editor.type.${one}`) }))}
      />
      {type === "money" && (
        <InputField
          size="lg"
          orientation="vertical"
          type="text"
          dir="ltr"
          maxLength={3}
          label={t("pz-templates:editor.variable.currency")}
          value={variable.currency ?? ""}
          onChange={(event) => set({ currency: event.target.value.toUpperCase().replace(/[^A-Z]/g, "") })}
        />
      )}
      {type === "choice" && doc.kind !== "project" && (
        <SelectField
          size="lg"
          label={t("pz-templates:fields.options_from")}
          value={from}
          onValueChange={(next) => {
            const id = next ?? "";
            if (id !== from)
              set({
                options_from: id === "priority" ? "priority" : id ? { field: id } : undefined,
                options: id ? undefined : [],
                default: undefined,
              });
          }}
          options={[
            { value: "", label: t("pz-templates:fields.enter_options") },
            { value: "priority", label: t("priority") },
            ...choices.map((one) => ({ value: one.id, label: label(one.name, currentLocale) })),
            ...(typeof source === "object" && !choices.some((one) => one.id === source.field)
              ? [{ value: source.field, label: t("pz-templates:fields.missing") }]
              : []),
          ]}
        />
      )}
      {type === "choice" && !variable.options_from && (
        <fieldset className="flex flex-col gap-2">
          <legend className="pb-1 text-body-sm-medium text-primary">{t("pz-templates:editor.variable.options")}</legend>
          {options.map((option, index) => (
            <div key={option.key} className="flex items-center gap-2">
              <Input
                size="md"
                dir="ltr"
                value={option.name.en ?? ""}
                aria-label={t("pz-templates:editor.variable.option_en", { number: index + 1 })}
                placeholder={t("pz-common:name.en")}
                onChange={(event) =>
                  setOptions(
                    options.map((one) =>
                      one === option ? { ...one, name: { ...one.name, en: event.target.value } } : one
                    )
                  )
                }
              />
              <Input
                size="md"
                dir="rtl"
                lang="ar"
                value={option.name.ar ?? ""}
                aria-label={t("pz-templates:editor.variable.option_ar", { number: index + 1 })}
                placeholder={t("pz-common:name.ar")}
                onChange={(event) =>
                  setOptions(
                    options.map((one) =>
                      one === option ? { ...one, name: { ...one.name, ar: event.target.value } } : one
                    )
                  )
                }
              />
              <ProposedIcon
                shown={
                  fill.isProposed(key + ".option." + option.key, "ar") ||
                  fill.isProposed(key + ".option." + option.key, "en")
                }
              />
              <IconButton
                variant="ghost"
                size="sm"
                aria-label={t("pz-templates:editor.variable.remove_option", { number: index + 1 })}
                icon={<Icon icon={DeleteOutline} />}
                onClick={() => setOptions(options.filter((one) => one !== option))}
              />
            </div>
          ))}
          <div>
            <Button
              variant="ghost"
              size="sm"
              stretch="auto"
              icon={<Icon icon={AddOutline} />}
              label={t("pz-templates:editor.variable.add_option")}
              onClick={() =>
                setOptions([
                  ...options,
                  {
                    key: keyFor(
                      `option ${options.length + 1}`,
                      options.map((one) => one.key)
                    ),
                    name: { en: "", ar: "" },
                  },
                ])
              }
            />
          </div>
        </fieldset>
      )}
      {type === "choice" && doc.kind === "project" && variable.options_from && (
        <p className="text-body-sm-regular text-secondary">{t("pz-templates:editor.variable.options_from")}</p>
      )}
      {defaultInput()}
      <div className="-ms-2">
        <CheckboxField
          size="lg"
          label={t("pz-templates:editor.variable.required")}
          checked={!!variable.required}
          onCheckedChange={(checked) => set({ required: checked ? true : undefined })}
        />
      </div>
      {(["en", "ar"] as const).map((side) => (
        <InputField
          key={side}
          size="lg"
          orientation="vertical"
          type="text"
          dir={side === "ar" ? "rtl" : "ltr"}
          lang={side}
          maxLength={500}
          label={t(`pz-templates:editor.variable.help_${side}`)}
          hint={fill.isProposed(key + ".help", side) ? t("pz-ai:fill.proposed") : undefined}
          value={variable.help?.[side] ?? ""}
          onChange={(event) => {
            const help = { en: variable.help?.en ?? "", ar: variable.help?.ar ?? "", [side]: event.target.value };
            set({ help: help.en || help.ar ? help : undefined });
          }}
        />
      ))}
      {problems && (
        <ul className="flex flex-col gap-0.5 text-body-xs-regular text-danger-primary">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

type Props = {
  initial?: string;
  select: (n: number) => void;
  doc: TPayload;
  change: TChange;
  readOnly: boolean;
  problems: Map<string, string[]>;
};

/** The values a person fills in when using the template, in the order they are asked. */
export function VariablesPanel({ doc, change, readOnly, problems, initial, select }: Props) {
  const { t, currentLocale } = useTranslation();
  const fill = useFill(variablePairs(doc.variables), (address, side, text) =>
    change((now) => putTranslation(now, address, side, text))
  );
  const [open, setOpen] = useState<string | null>(initial ?? null);
  const [refused, setRefused] = useState<{ key: string; items: number[] } | null>(null);
  const remove = (key: string) => {
    const uses = usesOf(doc, key);
    if (uses.length) {
      setRefused({ key, items: uses.flatMap((use) => (use.kind === "item" ? [use.n] : [])) });
      return;
    }
    setRefused(null);
    change((now) => removeVariable(now, key));
  };

  return (
    <div className="flex flex-col gap-2">
      {!readOnly && doc.variables.length > 0 && <FillBar fill={fill} />}
      {doc.variables.length === 0 && (
        <p className="text-body-sm-regular text-secondary">{t("pz-templates:editor.variable.none")}</p>
      )}
      <ul className="flex flex-col">
        {doc.variables.map((variable, index) => {
          const name =
            (currentLocale === "ar" ? variable.name.ar || variable.name.en : variable.name.en || variable.name.ar) ||
            t("pz-templates:editor.variable.unnamed");
          const isOpen = open === variable.key && !readOnly;
          return (
            <li
              key={variable.key}
              id={"pz-variable-" + variable.key}
              className="border-b border-subtle"
              draggable={!readOnly && !isOpen}
              onDragStart={(event) => event.dataTransfer.setData("application/x-pz-variable", variable.key)}
              onDragOver={(event) => {
                if (!readOnly) event.preventDefault();
              }}
              onDrop={(event) => {
                if (readOnly) return;
                const key = event.dataTransfer.getData("application/x-pz-variable");
                if (!key) return;
                event.preventDefault();
                change((now) => {
                  const rows = [...now.variables];
                  const from = rows.findIndex((row) => row.key === key);
                  if (from === -1 || from === index) return now;
                  rows.splice(index, 0, ...rows.splice(from, 1));
                  return { ...now, variables: rows };
                });
              }}
            >
              <div className="flex items-center gap-2 py-2">
                <button
                  type="button"
                  className="flex min-w-0 flex-1 items-baseline gap-2 text-start"
                  aria-expanded={isOpen}
                  disabled={readOnly}
                  onClick={() => setOpen(isOpen ? null : variable.key)}
                >
                  <span className="truncate text-body-sm-medium text-primary" dir="auto">
                    {name}
                  </span>
                  <span className="shrink-0 text-body-xs-regular text-tertiary">
                    {t(`pz-templates:editor.type.${variable.type}`)}
                    {variable.required && ` · ${t("pz-templates:editor.variable.required_short")}`}
                  </span>
                </button>
                {problems.has(variable.key) && (
                  <span className="text-body-xs-regular text-danger-primary">
                    {t("pz-templates:editor.variable.to_correct")}
                  </span>
                )}
                {!readOnly && (
                  <>
                    <IconButton
                      variant="ghost"
                      size="sm"
                      disabled={index === 0}
                      aria-label={t("pz-templates:editor.variable.move_up", { name })}
                      icon={<Icon icon={ChevronUpOutline} />}
                      onClick={() => change((now) => moveVariable(now, variable.key, -1))}
                    />
                    <IconButton
                      variant="ghost"
                      size="sm"
                      disabled={index === doc.variables.length - 1}
                      aria-label={t("pz-templates:editor.variable.move_down", { name })}
                      icon={<Icon icon={ChevronDownOutline} />}
                      onClick={() => change((now) => moveVariable(now, variable.key, 1))}
                    />
                    <IconButton
                      variant="ghost"
                      size="sm"
                      aria-label={t("pz-templates:editor.variable.delete", { name })}
                      icon={<Icon icon={DeleteOutline} />}
                      onClick={() => remove(variable.key)}
                    />
                  </>
                )}
              </div>
              {refused?.key === variable.key && (
                <p className="pb-2 text-body-xs-regular text-danger-primary" role="alert">
                  {refused.items.length
                    ? t("pz-templates:editor.variable.in_use_items", { items: refused.items.join(", ") })
                    : t("pz-templates:editor.variable.in_use")}
                  {refused.items.map((n) => (
                    <button key={n} type="button" className="ms-2 underline" onClick={() => select(n)}>
                      {t("pz-templates:editor.item_number", { n })}
                    </button>
                  ))}
                </p>
              )}
              {isOpen && (
                <VariableEditor
                  fill={fill}
                  variable={variable}
                  doc={doc}
                  change={change}
                  problems={problems.get(variable.key)}
                />
              )}
            </li>
          );
        })}
      </ul>
      {!readOnly && (
        <div>
          <Button
            variant="ghost"
            size="md"
            stretch="auto"
            icon={<Icon icon={AddOutline} />}
            label={t("pz-templates:editor.variable.add")}
            onClick={() => {
              let key = "";
              change((now) => {
                const added = addVariable(now, "text");
                key = added.key;
                return added.doc;
              });
              setOpen(key);
            }}
          />
        </div>
      )}
    </div>
  );
}
