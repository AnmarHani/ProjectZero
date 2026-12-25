// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { FieldInput } from "./field-input";
import type { TAnswerErrors, TAnswers, TForm } from "./types";

type Props = {
  form: TForm;
  values: TAnswers;
  errors?: TAnswerErrors;
  onChange: (fieldId: string, value: TAnswers[string]) => void;
  disabled?: boolean;
  /** Of the labels. Without it, the language of the person. */
  locale?: string;
};

/** The form of a request type, as the person who fills it in sees it. */
export function ProjectZeroFormRenderer({ form, values, errors, onChange, disabled, locale }: Props) {
  const { currentLocale } = useTranslation();
  const language = locale ?? currentLocale;
  return (
    <div className="flex flex-col gap-8">
      {form.sections.map(({ key, title, questions }) => {
        const heading = inLanguage(title, language);
        return (
          <section key={key} aria-label={heading || undefined} className="flex flex-col gap-5">
            {heading && <h3 className="text-h6-medium text-primary">{heading}</h3>}
            {questions.map((question) => (
              <FieldInput
                key={question.field_id}
                question={question}
                value={values[question.field_id]}
                error={errors?.[question.field_id]}
                onChange={(value) => onChange(question.field_id, value)}
                disabled={disabled}
                language={language}
              />
            ))}
          </section>
        );
      })}
    </div>
  );
}
