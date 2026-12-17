// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import type { TEntry } from "@/orgdesk/services/access.service";
import type { TName } from "@/orgdesk/services/me.service";

/** A text in both languages, as it is written in an editor. */
export type TTexts = Omit<TName, "label">;

export type TQuestionType = "text" | "long_text" | "number" | "date" | "dropdown" | "checkbox";

export type TOption = { key: string; id: string | null; label: TTexts };

/** Every `key` is made in the browser and never changes. The server adds the IDs when the draft is saved. */
export type TQuestion = {
  key: string;
  field_id: string | null;
  type: TQuestionType;
  label: TTexts;
  help: TTexts;
  required: boolean;
  /** Filled for a dropdown only. */
  options: TOption[];
};

export type TSection = { key: string; title: TTexts; questions: TQuestion[] };

export type TFormDraft = { sections: TSection[] };

export type TDraft = { form: TFormDraft; chain: { steps: [] } };

export type TTypeSummary = {
  id: string;
  department_id: string;
  name: TName;
  icon: TLogoProps;
  state: "draft" | "published" | "retired";
  /** The published one. Null until the type is published for the first time. */
  version: number | null;
  unpublished_changes: boolean;
  updated_at: string;
};

export type TPeopleList = "requesters" | "resolvers" | "viewers";

/** Something that keeps a draft from being saved or published, and the section, question or option it is about. */
export type TProblem = { code: string; key?: string };

export type TRequestType = TTypeSummary & {
  draft: TDraft;
  people: Record<TPeopleList, TEntry[]> & {
    /** Listed, but without the role that lets them resolve in this department. */
    resolvers_not_eligible: { id: string; display_name: string }[];
  };
  admins_can_read: boolean;
};
