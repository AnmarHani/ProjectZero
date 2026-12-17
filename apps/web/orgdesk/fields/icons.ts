// SPDX-License-Identifier: AGPL-3.0-only

import {
  AttachOutline,
  ClockOutline,
  DollarOutline,
  EstimateOutline,
  FormulaOutline,
  LabelsOutline,
  LinkOutline,
  RelationsOutline,
  StarOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import { QUESTION_ICONS } from "@/orgdesk/components/request-types/builder/question-types";
import type { TFieldType } from "./types";

/** In the order in which the types are offered. */
export const FIELD_ICONS: Record<TFieldType | "formula", typeof StarOutline> = {
  text: QUESTION_ICONS.text,
  long_text: QUESTION_ICONS.long_text,
  number: QUESTION_ICONS.number,
  money: DollarOutline,
  date: QUESTION_ICONS.date,
  datetime: ClockOutline,
  dropdown: QUESTION_ICONS.dropdown,
  labels: LabelsOutline,
  person: UserOutline,
  checkbox: QUESTION_ICONS.checkbox,
  rating: StarOutline,
  progress: EstimateOutline,
  link: LinkOutline,
  file: AttachOutline,
  relation: RelationsOutline,
  formula: FormulaOutline,
};
