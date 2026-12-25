// SPDX-License-Identifier: AGPL-3.0-only

import type { TFormQuestion } from "@/projectzero/components/forms/types";
import type { TQuestionType, TTexts } from "@/projectzero/components/request-types/types";
import type { TPlaceType } from "@/projectzero/services/access.service";
import type { TName } from "@/projectzero/services/me.service";

/** What a form can ask, and what only a work item has. */
export type TFieldType = TQuestionType | "progress" | "relation" | "formula";

export type TFileValue = { id: string; name: string; size: number };
export type TDepartmentValue = { id: string; name: string };
export type TItemValue = { id: string; ref: string; name: string; project_id: string };
/** What stands for a work item that the reader cannot open. */
export type TPrivateValue = { private: true };

/**
 * A number and an amount are text, as they were typed. A date is `YYYY-MM-DD`, a date with a time is ISO 8601 with an
 * offset, a choice is the ID of its option, and a person is a user ID.
 */
export type TFormulaError = { error: string; message: string };
export type TFieldValue =
  | TFormulaError
  | string
  | number
  | boolean
  | string[]
  | TFileValue
  | TFileValue[]
  | TDepartmentValue
  | TItemValue
  | TPrivateValue
  | null;

export const isFileType = (type: TFieldType): boolean => type === "file" || type === "files";

/** The files of a field for one file or for several. */
export const filesOf = (value: TFieldValue | undefined): TFileValue[] =>
  [value ?? []].flat().filter((one): one is TFileValue => typeof one === "object" && "size" in one);

/** The IDs of a field that can hold several, such as people. */
export const idsOf = (value: TFieldValue | undefined): string[] =>
  Array.isArray(value) ? value.filter((one) => typeof one === "string") : [];

/** The server takes a file, a department and a work item by their ID, and gives them back with what a screen shows. */
export const asSent = (value: TFieldValue): TFieldValue => {
  if (Array.isArray(value)) return value.map((one) => (typeof one === "string" ? one : one.id));
  return value !== null && typeof value === "object" && "id" in value ? value.id : value;
};

/** By field ID. */
export type TItemValues = Record<string, TFieldValue>;

export type TFieldConfig = { currency?: string; source?: string; source_ids?: string; result_type?: string };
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

/** Mirrors `apps/api/projectzero/items/fields.py:stored_type` for formula fields. */
export function storedType(field: { type: TFieldType; config?: TFieldConfig }): Exclude<TFieldType, "formula"> | null {
  if (field.type !== "formula") return field.type;
  const resultKind = String(field.config?.result_type ?? "").split(":")[0];
  if (
    resultKind === "checkbox" ||
    resultKind === "date" ||
    resultKind === "datetime" ||
    resultKind === "money" ||
    resultKind === "number"
  ) {
    return resultKind;
  }
  return resultKind === "text" ? "long_text" : null;
}
