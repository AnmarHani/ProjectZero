// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import type { TField, TFieldType } from "@/projectzero/fields/types";
import type { TPlace } from "@/projectzero/services/access.service";
import { FormulaPanel } from "./formula/formula-panel";
import { CurrencyPanel } from "./currency-panel";
import type { TDraftConfig } from "./draft";
import { OptionsEditor } from "./options-editor";
import type { TSide } from "@/projectzero/ai/fill";

export type TPanelProps = {
  /** The field as it is in the dialog now. */
  field: TField;
  config: TDraftConfig;
  onConfigChange: (change: Partial<TDraftConfig>) => void;
  place: TPlace;
  projectId: string;
  formulaId?: string;
  onFormulaChecked: (source: string | null) => void;
  /** Texts of what is wrong, by the part of the field. */
  errors: { config?: string; options?: string };
  /** Whether the Translate button filled in this text and nobody has changed it since. */
  proposed?: (key: string, side: TSide) => boolean;
};

/** What the dialog asks besides for a field of this type. */
export const FIELD_TYPE_PANELS: Partial<Record<TFieldType, ComponentType<TPanelProps>>> = {
  formula: FormulaPanel,
  money: CurrencyPanel,
  dropdown: OptionsEditor,
  labels: OptionsEditor,
};

/** In the order in which they are offered. The names are in `pz-field-settings:type`. */
export const FIELD_TYPES = Object.entries(FIELD_ICONS) as [TFieldType, (typeof FIELD_ICONS)["text"]][];
