// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { Input } from "@makeplane/propel/components/input";
import { InputGroup } from "@makeplane/propel/elements/input";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { AddOutline } from "@makeplane/propel/icons";
import { useContext } from "react";
import { useTranslation } from "@plane/i18n";
import { ProposedIcon } from "@/projectzero/ai/fill-bar";
import { FillMarks } from "@/projectzero/ai/fill-marks";
import { SearchSelect } from "@/projectzero/components/search-select";
import { useCurrencies } from "@/projectzero/i18n/currencies";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { WITH_OPTIONS } from "../types";
import type { TOption, TQuestion, TSection, TTexts } from "../types";
import { helpKey, labelKey } from "./fill-texts";
import { MOST, newOption, stepOption } from "./form-edit";
import { MoveMenu } from "./move-menu";
import { QUESTION_ICONS } from "./question-types";
import { TextsInput, textsInput } from "./texts-input";
import type { TBuilderLanguage } from "./texts-input";

type Props<T> = { language: TBuilderLanguage; value: T; onChange: (change: Partial<T>) => void };

const isEmpty = ({ en, ar }: TTexts) => !en && !ar;

export function SectionEditor({ language, value, onChange }: Props<TSection>) {
  const { t } = useTranslation();
  return (
    <TextsInput
      label={t("pz-request-types:form.section_title")}
      hint={t("pz-request-types:form.section_hint")}
      language={language}
      value={value.title}
      fillKey={value.key}
      onChange={(title) => onChange({ title })}
      isNew={isEmpty(value.title)}
    />
  );
}

export function QuestionEditor({ language, value: question, onChange }: Props<TQuestion>) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-4">
      <p className="flex items-center gap-2 text-body-xs-medium text-secondary">
        <Icon icon={QUESTION_ICONS[question.type]} />
        {t(`pz-request-types:type.${question.type}`)}
      </p>
      <TextsInput
        label={t("pz-request-types:form.question")}
        language={language}
        value={question.label}
        fillKey={labelKey(question.key)}
        onChange={(label) => onChange({ label })}
        isNew={isEmpty(question.label)}
      />
      <TextsInput
        label={t("pz-request-types:form.help")}
        hint={t("pz-request-types:form.help_hint")}
        language={language}
        value={question.help}
        fillKey={helpKey(question.key)}
        onChange={(help) => onChange({ help })}
      />
      {WITH_OPTIONS.has(question.type) && (
        <Options language={language} value={question.options} onChange={(options) => onChange({ options })} />
      )}
      {question.type === "money" && <Currency value={question} onChange={onChange} />}
      {/* The field brings 8 px of its own, which the fields above do not have. */}
      <div className="-ms-2">
        <SwitchField
          size="md"
          switchSize="sm"
          label={t("pz-request-types:form.required")}
          description={t(`pz-request-types:form.required_${question.type === "checkbox" ? "tick" : "answer"}`)}
          checked={question.required}
          onCheckedChange={(required) => onChange({ required })}
        />
      </div>
    </div>
  );
}

function Currency({ value: { config }, onChange }: Pick<Props<TQuestion>, "value" | "onChange">) {
  const { t } = useTranslation();
  const currencies = useCurrencies();
  return (
    <SearchSelect
      label={t("pz-field-settings:currency")}
      placeholder={t("pz-field-settings:currency")}
      options={currencies.map(({ code, label }) => ({ value: code, label }))}
      value={config?.currency ?? ""}
      onChange={(currency) => onChange({ config: { currency } })}
    />
  );
}

type OptionsProps = { language: TBuilderLanguage; value: TOption[]; onChange: (options: TOption[]) => void };

function Options({ language, value: options, onChange }: OptionsProps) {
  const { t } = useTranslation();
  const isProposed = useContext(FillMarks);
  const move = (key: string, by: -1 | 1) => {
    const next = stepOption(options, key, by);
    return next && (() => onChange(next));
  };
  const add = () => options.length < MOST.options && onChange([...options, newOption()]);

  return (
    <fieldset className="flex flex-col gap-1.5">
      <legend className="mb-1.5 text-body-xs-medium text-primary">{t("pz-request-types:form.options")}</legend>
      {options.map((option, index) => {
        const { onChange: write, ...input } = textsInput(option.label, language, (label) =>
          onChange(options.map((one) => (one === option ? { ...one, label } : one)))
        );
        const number = t("pz-request-types:form.option", { number: index + 1 });
        return (
          <div key={option.key} className="flex items-center gap-1">
            <InputGroup size="lg">
              <Input
                {...input}
                size="lg"
                type="text"
                placeholder={input.placeholder || number}
                aria-label={number}
                onChange={write}
                // Writing a list without leaving the keyboard: Enter starts the next option.
                onKeyDown={(event) => {
                  if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
                  event.preventDefault();
                  add();
                }}
                // oxlint-disable-next-line jsx-a11y/no-autofocus -- the option that "Add option" has just made
                autoFocus={option.id === null && index === options.length - 1 && index > 1}
              />
            </InputGroup>
            <ProposedIcon shown={isProposed(option.key, language)} />
            <MoveMenu
              label={t("pz-request-types:more", { name: inLanguage(option.label, language) || number })}
              onUp={move(option.key, -1)}
              onDown={move(option.key, 1)}
              remove={
                options.length > 1
                  ? {
                      label: t("pz-request-types:form.remove_option"),
                      onClick: () => onChange(options.filter((one) => one !== option)),
                    }
                  : null
              }
            />
          </div>
        );
      })}
      <div>
        <Button
          variant="ghost"
          size="md"
          stretch="auto"
          icon={<Icon icon={AddOutline} />}
          label={t("pz-request-types:form.add_option")}
          disabled={options.length >= MOST.options}
          onClick={add}
        />
      </div>
    </fieldset>
  );
}
