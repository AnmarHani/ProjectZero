// SPDX-License-Identifier: AGPL-3.0-only

import { EstimateOutline, FormulaOutline, RelationsOutline } from "@makeplane/propel/icons";
import type { StarOutline } from "@makeplane/propel/icons";
import { QUESTION_ICONS } from "@/projectzero/components/request-types/builder/question-types";
import type { TFieldType } from "./types";

/** In the order in which the types are offered. */
export const FIELD_ICONS: Record<TFieldType, typeof StarOutline> = {
  ...QUESTION_ICONS,
  progress: EstimateOutline,
  relation: RelationsOutline,
  formula: FormulaOutline,
};
