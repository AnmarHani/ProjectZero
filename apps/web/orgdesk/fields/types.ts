// SPDX-License-Identifier: AGPL-3.0-only

import type { TFormQuestion } from "@/orgdesk/components/forms/types";
import type { TQuestionType, TTexts } from "@/orgdesk/components/request-types/types";
import type { TPlaceType } from "@/orgdesk/services/access.service";
import type { TName } from "@/orgdesk/services/me.service";

/** The first six are also the types of question in a form. */
export type TFieldType =
  | TQuestionType
  | "money"
  | "datetime"
  | "labels"
  | "person"
  | "rating"
  | "progress"
  | "link"
  | "file"
  | "relation";

export type TFileValue = { id: string; name: string; size: number };
export type TItemValue = { id: string; ref: string; name: string; project_id: string };
/** What stands for a work item that the reader cannot open. */
export type TPrivateValue = { private: true };

/**
 * A number and an amount are text, as they were typed. A date is `YYYY-MM-DD`, a date with a time is ISO 8601 with an
 * offset, a choice is the ID of its option, and a person is a user ID.
 */
export type TFieldValue = string | number | boolean | string[] | TFileValue | TItemValue | TPrivateValue | null;

/** By field ID. */
export type TItemValues = Record<string, TFieldValue>;

export type TFieldConfig = { currency?: string };
export type TFieldOption = { id: string; label: TName; color: string; archived: boolean };

export type TField = {
  id: string;
  /** `customproperty_<id>`, its name among the display properties and filters of Plane. */
  key: string;
  type: TFieldType;
  scope: { kind: TPlaceType | "type"; id: string | null };
  name: TName;
  help: TName;
  required: boolean;
  default: TFieldValue;
  config: TFieldConfig;
  options: TFieldOption[];
  /** IDs of roles. Filled only for who may manage the field. */
  view_roles: string[];
  edit_roles: string[];
  /** Whether the reader may change values of this field at the place that was asked for. */
  can_edit: boolean;
  hidden_at: string | null;
  purge_at: string | null;
};

/** What `POST` and `PATCH` take. An option without an ID is new. */
export type TFieldChange = {
  name: TTexts;
  help: TTexts;
  type: TFieldType;
  required: boolean;
  default: TFieldValue;
  config: TFieldConfig;
  options: { id?: string; label: TTexts; color: string }[];
  view_roles: string[];
  edit_roles: string[];
};

/** A field in the shape of a question, which is what the inputs and `validateAnswers` take. */
export const asQuestion = ({ id, name, ...field }: TField): TFormQuestion => ({ ...field, field_id: id, label: name });
