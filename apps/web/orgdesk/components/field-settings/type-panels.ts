// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import { FIELD_ICONS } from "@/orgdesk/fields/icons";
import type { TField, TFieldType } from "@/orgdesk/fields/types";
import type { TPlace } from "@/orgdesk/services/access.service";
import { CurrencyPanel } from "./currency-panel";
import type { TDraftConfig } from "./draft";
import { OptionsEditor } from "./options-editor";
import type { TSide } from "@/orgdesk/ai/fill";

export type TPanelProps = {
  /** The field as it is in the dialog now. */
  field: TField;
  config: TDraftConfig;
  onConfigChange: (change: Partial<TDraftConfig>) => void;
  place: TPlace;
  /** Texts of what is wrong, by the part of the field. */
  errors: { config?: string; options?: string };
  /** Whether the Translate button filled in this text and nobody has changed it since. */
  proposed?: (key: string, side: TSide) => boolean;
};

/** What the dialog asks besides for a field of this type. */
export const FIELD_TYPE_PANELS: Partial<Record<TFieldType | "formula", ComponentType<TPanelProps>>> = {
  money: CurrencyPanel,
  dropdown: OptionsEditor,
  labels: OptionsEditor,
};

/** In the order in which they are offered. The names are in `od-field-settings:type`. */
export const FIELD_TYPES = Object.entries(FIELD_ICONS) as [TFieldType | "formula", (typeof FIELD_ICONS)["text"]][];
