// SPDX-License-Identifier: AGPL-3.0-only

import {
  AlignLeftOutline,
  AttachOutline,
  BuildingOutline,
  CalendarOutline,
  CheckSquareOutline,
  ClockOutline,
  DollarOutline,
  DropdownOutline,
  FileStackOutline,
  HashOutline,
  LabelsOutline,
  LinkOutline,
  MailOutline,
  MembersOutline,
  PhoneOutline,
  StarOutline,
  TextOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import type { TQuestionType } from "../types";

/** In the order in which they are offered. The names are in `pz-request-types:type`. */
export const QUESTION_TYPES: [TQuestionType, typeof TextOutline][] = [
  ["text", TextOutline],
  ["long_text", AlignLeftOutline],
  ["number", HashOutline],
  ["money", DollarOutline],
  ["date", CalendarOutline],
  ["datetime", ClockOutline],
  ["checkbox", CheckSquareOutline],
  ["dropdown", DropdownOutline],
  ["labels", LabelsOutline],
  ["rating", StarOutline],
  ["person", UserOutline],
  ["people", MembersOutline],
  ["department", BuildingOutline],
  ["email", MailOutline],
  ["phone", PhoneOutline],
  ["link", LinkOutline],
  ["file", AttachOutline],
  ["files", FileStackOutline],
];

export const QUESTION_ICONS = Object.fromEntries(QUESTION_TYPES) as Record<TQuestionType, typeof TextOutline>;
