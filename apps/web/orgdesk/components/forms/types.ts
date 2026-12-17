// SPDX-License-Identifier: AGPL-3.0-only

import type { TQuestion, TTexts } from "@/orgdesk/components/request-types/types";
import type { TFieldConfig, TFieldType, TItemValues } from "@/orgdesk/fields/types";

/** A question of a form, or a custom field. */
export type TFormQuestion = Pick<TQuestion, "label" | "help" | "required"> & {
  field_id: string;
  type: TFieldType;
  options: { id: string; label: TTexts; color?: string; archived?: boolean }[];
  config?: TFieldConfig;
};

export type TForm = { sections: { key: string; title: TTexts; questions: TFormQuestion[] }[] };

/** By `field_id`. */
export type TAnswers = TItemValues;

/** What is wrong with an answer, by `field_id`. The text is `od-forms:error.<code>` or, for a field, `od-fields:error.<code>`. */
export type TAnswerErrors = Record<string, string>;
