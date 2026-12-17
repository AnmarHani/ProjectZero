// SPDX-License-Identifier: AGPL-3.0-only

import {
  AlignLeftOutline,
  CalendarOutline,
  CheckSquareOutline,
  DropdownOutline,
  HashOutline,
  TextOutline,
} from "@makeplane/propel/icons";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import type { TQuestionType } from "../types";

/** In the order in which they are offered. The names are in `od-request-types:type`. */
export const QUESTION_TYPES: [TQuestionType, IconGlyph][] = [
  ["text", TextOutline],
  ["long_text", AlignLeftOutline],
  ["number", HashOutline],
  ["date", CalendarOutline],
  ["dropdown", DropdownOutline],
  ["checkbox", CheckSquareOutline],
];

export const QUESTION_ICONS = Object.fromEntries(QUESTION_TYPES) as Record<TQuestionType, IconGlyph>;
