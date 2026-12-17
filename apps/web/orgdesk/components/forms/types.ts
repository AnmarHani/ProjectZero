// SPDX-License-Identifier: AGPL-3.0-only

import type { TQuestion, TTexts } from "@/orgdesk/components/request-types/types";

export type TFormQuestion = Pick<TQuestion, "type" | "label" | "help" | "required"> & {
  field_id: string;
  options: { id: string; label: TTexts }[];
};

export type TForm = { sections: { key: string; title: TTexts; questions: TFormQuestion[] }[] };

/** By `field_id`. A number is text as it was typed, a date is `YYYY-MM-DD`, a choice is the ID of its option. */
export type TAnswers = Record<string, string | boolean | null>;

/** What is wrong with an answer, by `field_id`. The text is `od-forms:error.<code>`. */
export type TAnswerErrors = Record<string, string>;
