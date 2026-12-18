// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Input } from "@makeplane/propel/components/input";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { AddOutline, ChevronDownOutline, ChevronUpOutline, DeleteOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { NameFields } from "@/orgdesk/components/name-fields";
import type { TPayload, TVariable, TVariableType } from "@/orgdesk/services/template.service";
import { addVariable, changeVariable, isKey, keyFor, moveVariable, removeVariable, renameKey, usesOf } from "../draft";
import { RuleInput } from "./rule-input";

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
  variable: TVariable;
  doc: TPayload;
  change: TChange;
  problems?: string[];
  /** Told when the key changes, so that the variable stays open. */
  onKey: (key: string) => void;
};

function VariableEditor({ variable, doc, change, problems, onKey }: EditorProps) {
  const { t } = useTranslation();
  const { key, type } = variable;
  const set = (part: Partial<TVariable>) => change((now) => changeVariable(now, key, part));
  const isUsed = usesOf(doc, key).length > 0;
  const others = doc.variables.filter((one) => one.key !== key).map((one) => one.key);
  const [typedKey, setTypedKey] = useState(key);
  const keyProblem = !isKey(typedKey)
    ? t("od-templates:editor.variable.key_wrong")
    : others.includes(typedKey)
      ? t("od-templates:editor.variable.key_taken")
      : undefined;

  const names = { en: variable.name.en ?? "", ar: variable.name.ar ?? "" };
  // While nothing names the variable, its key follows its English name.
  const rename = (next: { en: string; ar: string }) => {
    const followed = !isUsed && key === keyFor(names.en || "value", others);
    const newKey = followed ? keyFor(next.en || "value", others) : key;
    change((now) => changeVariable(newKey === key ? now : renameKey(now, key, newKey), newKey, { name: next }));
    if (newKey !== key) {
      setTypedKey(newKey);
      onKey(newKey);
    }
  };

  const defaultInput = () => {
    const value = variable.default;
    if (type === "date")
      return (
        <RuleInput
          label={t("od-templates:editor.variable.default_date")}
          value={(value as { rule?: string } | undefined)?.rule ?? ""}
          doc={doc}
          onChange={(rule) => set({ default: rule.trim() ? { rule } : undefined })}
        />
      );
    if (type === "person")
      return (
        <CheckboxField
          size="lg"
          label={t("od-templates:editor.variable.default_creator")}
          checked={!!value}
          onCheckedChange={(checked) => set({ default: checked ? { role: "creator" } : undefined })}
        />
      );
    if (type === "yes_no" || type === "choice")
      return (
        <SelectField
          size="lg"
          label={t("od-templates:editor.variable.default")}
          value={value === undefined ? "" : String(value)}
          onValueChange={(next) => {
            if (!next) set({ default: undefined });
            else set({ default: type === "yes_no" ? next === "true" : next });
          }}
          options={[
            { value: "", label: t("od-templates:editor.variable.no_default") },
            ...(type === "yes_no"
              ? [
                  { value: "true", label: t("od-templates:editor.variable.yes") },
                  { value: "false", label: t("od-templates:editor.variable.no") },
                ]
              : (variable.options ?? []).map((option) => ({
                  value: option.key,
                  label: option.name.en || option.name.ar || option.key,
                }))),
          ]}
        />
      );
    const isNumber = type === "number" || type === "money";
    return (
      <InputField
        size="lg"
        orientation="vertical"
        type={isNumber ? "number" : "text"}
        dir="auto"
        label={t("od-templates:editor.variable.default")}
        value={value === undefined ? "" : String(value)}
        onChange={(event) => {
          const text = event.target.value;
          if (!text) set({ default: undefined });
          else set({ default: isNumber ? Number(text) : text });
        }}
      />
    );
  };

  const options = variable.options ?? [];
  const setOptions = (next: NonNullable<TVariable["options"]>) => set({ options: next });

  return (
    <div className="flex flex-col gap-3 px-1 pt-2 pb-4">
      <NameFields value={names} onChange={rename} />
      <InputField
        size="lg"
        orientation="vertical"
        type="text"
        dir="ltr"
        label={t("od-templates:editor.variable.key")}
        hint={
          isUsed
            ? t("od-templates:editor.variable.key_in_use")
            : t("od-templates:editor.variable.key_about", { example: `{{${key}}}` })
        }
        value={typedKey}
        disabled={isUsed}
        error={typedKey !== key ? keyProblem : undefined}
        onChange={(event) => {
          const next = event.target.value.toLowerCase();
          setTypedKey(next);
          if (next !== key && isKey(next) && !others.includes(next)) {
            change((now) => renameKey(now, key, next));
            onKey(next);
          }
        }}
      />
      <SelectField
        size="lg"
        label={t("od-templates:editor.variable.type")}
        value={type}
        onValueChange={(next) =>
          next &&
          change((now) => ({
            ...now,
            variables: now.variables.map((one) => (one.key === key ? retyped(one, next as TVariableType) : one)),
          }))
        }
        options={TYPES.map((one) => ({ value: one, label: t(`od-templates:editor.type.${one}`) }))}
      />
      {type === "money" && (
        <InputField
          size="lg"
          orientation="vertical"
          type="text"
          dir="ltr"
          maxLength={3}
          label={t("od-templates:editor.variable.currency")}
          value={variable.currency ?? ""}
          onChange={(event) => set({ currency: event.target.value.toUpperCase().replace(/[^A-Z]/g, "") })}
        />
      )}
      {type === "choice" && !variable.options_from && (
        <fieldset className="flex flex-col gap-2">
          <legend className="pb-1 text-body-sm-medium text-primary">{t("od-templates:editor.variable.options")}</legend>
          {options.map((option, index) => (
            <div key={option.key} className="flex items-center gap-2">
              <Input
                size="md"
                dir="ltr"
                value={option.name.en ?? ""}
                aria-label={t("od-templates:editor.variable.option_en", { number: index + 1 })}
                placeholder={t("od-common:name.en")}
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
                aria-label={t("od-templates:editor.variable.option_ar", { number: index + 1 })}
                placeholder={t("od-common:name.ar")}
                onChange={(event) =>
                  setOptions(
                    options.map((one) =>
                      one === option ? { ...one, name: { ...one.name, ar: event.target.value } } : one
                    )
                  )
                }
              />
              <IconButton
                variant="ghost"
                size="sm"
                aria-label={t("od-templates:editor.variable.remove_option", { number: index + 1 })}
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
              label={t("od-templates:editor.variable.add_option")}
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
      {type === "choice" && variable.options_from && (
        <p className="text-body-sm-regular text-secondary">{t("od-templates:editor.variable.options_from")}</p>
      )}
      {defaultInput()}
      <div className="-ms-2">
        <CheckboxField
          size="lg"
          label={t("od-templates:editor.variable.required")}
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
          label={t(`od-templates:editor.variable.help_${side}`)}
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

type Props = { doc: TPayload; change: TChange; readOnly: boolean; problems: Map<string, string[]> };

/** The values a person fills in when using the template, in the order they are asked (design 11.14, "Variables"). */
export function VariablesPanel({ doc, change, readOnly, problems }: Props) {
  const { t, currentLocale } = useTranslation();
  const [open, setOpen] = useState<string | null>(null);
  const [refused, setRefused] = useState<{ key: string; items: number[] } | null>(null);
  // A variable keeps its row while its key follows its name, so the field being typed in keeps the focus.
  const ids = useRef(new Map<string, string>());
  const idOf = (key: string) => {
    let id = ids.current.get(key);
    if (!id) {
      id = crypto.randomUUID();
      ids.current.set(key, id);
    }
    return id;
  };
  const moved = (from: string, to: string) => {
    ids.current.set(to, idOf(from));
    ids.current.delete(from);
    setOpen((now) => (now === from ? to : now));
  };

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
      {doc.variables.length === 0 && (
        <p className="text-body-sm-regular text-secondary">{t("od-templates:editor.variable.none")}</p>
      )}
      <ul className="flex flex-col">
        {doc.variables.map((variable, index) => {
          const name =
            (currentLocale === "ar" ? variable.name.ar || variable.name.en : variable.name.en || variable.name.ar) ||
            t("od-templates:editor.variable.unnamed");
          const isOpen = open === variable.key && !readOnly;
          return (
            <li key={idOf(variable.key)} className="border-b border-subtle">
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
                    {t(`od-templates:editor.type.${variable.type}`)}
                    {variable.required && ` · ${t("od-templates:editor.variable.required_short")}`}
                  </span>
                </button>
                {problems.has(variable.key) && (
                  <span className="text-body-xs-regular text-danger-primary">
                    {t("od-templates:editor.variable.to_correct")}
                  </span>
                )}
                {!readOnly && (
                  <>
                    <IconButton
                      variant="ghost"
                      size="sm"
                      disabled={index === 0}
                      aria-label={t("od-templates:editor.variable.move_up", { name })}
                      icon={<Icon icon={ChevronUpOutline} />}
                      onClick={() => change((now) => moveVariable(now, variable.key, -1))}
                    />
                    <IconButton
                      variant="ghost"
                      size="sm"
                      disabled={index === doc.variables.length - 1}
                      aria-label={t("od-templates:editor.variable.move_down", { name })}
                      icon={<Icon icon={ChevronDownOutline} />}
                      onClick={() => change((now) => moveVariable(now, variable.key, 1))}
                    />
                    <IconButton
                      variant="ghost"
                      size="sm"
                      aria-label={t("od-templates:editor.variable.delete", { name })}
                      icon={<Icon icon={DeleteOutline} />}
                      onClick={() => remove(variable.key)}
                    />
                  </>
                )}
              </div>
              {refused?.key === variable.key && (
                <p className="pb-2 text-body-xs-regular text-danger-primary" role="alert">
                  {refused.items.length
                    ? t("od-templates:editor.variable.in_use_items", { items: refused.items.join(", ") })
                    : t("od-templates:editor.variable.in_use")}
                </p>
              )}
              {isOpen && (
                <VariableEditor
                  variable={variable}
                  doc={doc}
                  change={change}
                  problems={problems.get(variable.key)}
                  onKey={(next) => moved(variable.key, next)}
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
            label={t("od-templates:editor.variable.add")}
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
