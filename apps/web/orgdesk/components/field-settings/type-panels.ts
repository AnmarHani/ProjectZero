// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import type { IconGlyph } from "@makeplane/propel/components/icon";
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
import type { TField, TFieldType } from "@/orgdesk/fields/types";
import type { TPlace } from "@/orgdesk/services/access.service";
import { CurrencyPanel } from "./currency-panel";
import type { TDraftConfig } from "./draft";
import { OptionsEditor } from "./options-editor";

export type TPanelProps = {
  /** The field as it is in the dialog now. */
  field: TField;
  config: TDraftConfig;
  onConfigChange: (change: Partial<TDraftConfig>) => void;
  place: TPlace;
  /** Texts of what is wrong, by the part of the field. */
  errors: { config?: string; options?: string };
};

/** What the dialog asks besides for a field of this type. */
export const FIELD_TYPE_PANELS: Partial<Record<TFieldType | "formula", ComponentType<TPanelProps>>> = {
  money: CurrencyPanel,
  dropdown: OptionsEditor,
  labels: OptionsEditor,
};

/** In the order in which they are offered. The names are in `od-field-settings:type`. */
export const FIELD_TYPES: [TFieldType | "formula", IconGlyph][] = [
  ["text", QUESTION_ICONS.text],
  ["long_text", QUESTION_ICONS.long_text],
  ["number", QUESTION_ICONS.number],
  ["money", DollarOutline],
  ["date", QUESTION_ICONS.date],
  ["datetime", ClockOutline],
  ["dropdown", QUESTION_ICONS.dropdown],
  ["labels", LabelsOutline],
  ["person", UserOutline],
  ["checkbox", QUESTION_ICONS.checkbox],
  ["rating", StarOutline],
  ["progress", EstimateOutline],
  ["link", LinkOutline],
  ["file", AttachOutline],
  ["relation", RelationsOutline],
  ["formula", FormulaOutline],
];
