// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { observer } from "mobx-react";
import useSWR from "swr";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import { asSent, isFileType } from "@/projectzero/fields/types";
import type { TFieldValue } from "@/projectzero/fields/types";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { portalService } from "@/projectzero/services/portal.service";
import { Frame, type ControlProps } from "./frame";
import { ValueInput } from "./lists";

const NO_HELP = { en: "", ar: "" };
const isNothing = (value: unknown) =>
  value === undefined || value === null || value === "" || value === false || (Array.isArray(value) && !value.length);

/** The questions of the request type that the step sends, each with an answer or a value of an earlier step. */
export const AnswersField = observer(function AnswersField(props: ControlProps) {
  const { step, value, onChange, id, problem, disabled } = props;
  const { currentLocale } = useTranslation();
  const { data: user } = useUser();
  const type = typeof step.params.type === "string" ? step.params.type : "";
  const { data, error } = useSWR(
    user && type ? ["pz-automation-form", user.id, currentLocale, type] : null,
    () => portalService.type(type),
    { shouldRetryOnError: false, revalidateOnFocus: false }
  );
  // Without a type there is nothing to ask, and what is wrong with the type is said there.
  if (!type || error) return null;
  if (!data)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="52px" />
        <Loader.Item height="52px" />
      </Loader>
    );
  const answers = (value ?? {}) as Record<string, unknown>;
  const set = (question: string, next: unknown) => {
    const { [question]: _, ...rest } = answers;
    const all = isNothing(next) ? rest : { ...rest, [question]: next };
    onChange(Object.keys(all).length ? all : undefined);
  };
  const { sections } = data.form;
  return (
    <div className="flex flex-col gap-5">
      {sections.map((section) => {
        const title = inLanguage(section.title, currentLocale);
        return (
          <section key={section.key} aria-label={title || undefined} className="flex flex-col gap-5">
            {sections.length > 1 && title && (
              <h3 className="border-t border-subtle pt-4 text-body-xs-medium text-secondary">
                <bdi>{title}</bdi>
              </h3>
            )}
            {section.questions.map((question) => (
              <Answer
                key={question.field_id}
                step={step}
                id={`${id}-${question.field_id}`}
                question={question}
                isSometimes={!!(section.only_when ?? question.only_when)}
                value={answers[question.field_id]}
                problem={problem?.path[0] === question.field_id ? problem.message : undefined}
                disabled={disabled}
                onChange={(next) => set(question.field_id, next)}
              />
            ))}
          </section>
        );
      })}
    </div>
  );
});

type AnswerProps = {
  step: ControlProps["step"];
  id: string;
  question: TFormQuestion;
  /** It is asked only when other answers say so. */
  isSometimes: boolean;
  value: unknown;
  problem?: string;
  disabled: boolean;
  onChange: (value: unknown) => void;
};

function Answer({ step, id, question, isSometimes, value, problem, disabled, onChange }: AnswerProps) {
  const { t, currentLocale } = useTranslation();
  const { type, required } = question;
  const label = inLanguage(question.label, currentLocale);
  const isFile = isFileType(type);
  const help = [
    inLanguage(question.help, currentLocale),
    isSometimes && t("pz-flow:answers.sometimes"),
    isFile && t("pz-flow:answers.no_file"),
  ].filter(Boolean);
  return (
    <Frame id={id} label={label} help={help.join(" ")} required={required && !isSometimes} problem={problem}>
      {!isFile && (
        <ValueInput
          step={step}
          id={`${id}-value`}
          label={label}
          type={type}
          value={value}
          isInvalid={!!problem}
          disabled={disabled}
          onChange={onChange}
        >
          <FieldInput
            question={{ ...question, help: NO_HELP, required: false }}
            value={(value ?? null) as TFieldValue}
            disabled={disabled}
            onChange={(next) => onChange(asSent(next))}
          />
        </ValueInput>
      )}
    </Frame>
  );
}
