// SPDX-License-Identifier: AGPL-3.0-only

import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import type { TCalendar } from "@/projectzero/components/request-types/conditions";
import type { TQuestion, TTexts } from "@/projectzero/components/request-types/types";
import type { TFieldConfig, TFieldType, TItemValues } from "@/projectzero/fields/types";

/** A question of a form, or a custom field. */
export type TFormQuestion = Pick<TQuestion, "label" | "help" | "required"> & {
  field_id: string;
  /** Of a question, by which conditions name it and its options. */
  key?: string;
  only_when?: TConditionTree;
  type: TFieldType;
  options: { id: string; key?: string; label: TTexts; color?: string; archived?: boolean }[];
  config?: TFieldConfig;
};

export type TFormSection = { key: string; title: TTexts; questions: TFormQuestion[]; only_when?: TConditionTree };
export type TForm = {
  sections: TFormSection[];
  /** For conditions with relative days. */
  calendar?: TCalendar;
};

/** By `field_id`. */
export type TAnswers = TItemValues;

/** What is wrong with an answer, by `field_id`. The text is `pz-fields:error.<code>`. */
export type TAnswerErrors = Record<string, string>;
