// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssuePriorities, TLogoProps } from "@plane/types";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import type { APPROVER_ROLES } from "@/projectzero/services/access.service";
import type { TLink } from "@/projectzero/services/branding.service";
import type { TName } from "@/projectzero/services/me.service";
import type { TCalendar } from "./conditions";

/** A text in both languages, as it is written in an editor. */
export type TTexts = Omit<TName, "label">;

export type TQuestionType =
  | "text"
  | "long_text"
  | "number"
  | "money"
  | "date"
  | "datetime"
  | "checkbox"
  | "dropdown"
  | "labels"
  | "rating"
  | "person"
  | "people"
  | "department"
  | "email"
  | "phone"
  | "link"
  | "file"
  | "files";

/** The types whose answer is chosen from a list of options. */
export const WITH_OPTIONS = new Set<string>(["dropdown", "labels"] satisfies TQuestionType[]);

export type TOption = { key: string; id: string | null; label: TTexts };

/** Every `key` is made in the browser and never changes. The server adds the IDs when the draft is saved. */
export type TQuestion = {
  key: string;
  field_id: string | null;
  type: TQuestionType;
  label: TTexts;
  help: TTexts;
  required: boolean;
  /** Filled for one choice and several choices only. */
  options: TOption[];
  /** Of an amount only. */
  config?: { currency?: string };
  /** It is asked only when this is met. The conditions name questions and options by their `key`. */
  only_when?: TConditionTree;
};

export type TSection = { key: string; title: TTexts; questions: TQuestion[]; only_when?: TConditionTree };

export type TFormDraft = { sections: TSection[] };

/** A role is somebody else for each request. */
export type TStepAlternative = { kind: "person" | "team"; id: string };
export type TStepApprover = TStepAlternative | { kind: "role"; role: (typeof APPROVER_ROLES)[number] };

/** The steps of a request type are done in order. */
export type TChainStep = {
  key: string;
  name: TTexts;
  rule: "all" | "any";
  approvers: TStepApprover[];
  alternative?: TStepAlternative[];
  target?: { minutes: number } | null;
  hand_over?: boolean;
  escalate_after?: number | { minutes: number } | null;
  remind_after?: number | null;
  /** Otherwise the step is skipped. */
  only_when?: TConditionTree;
};
export type TChain = { steps: TChainStep[]; only_when?: TConditionTree };

export type TTimeGoal = "response" | "resolution";
/** Working minutes. Each priority stands on its own, including "none". */
export type TTimeTargets = Partial<Record<TIssuePriorities, Partial<Record<TTimeGoal, number>>>>;
export type TDraft = { form: TFormDraft; chain: TChain; targets?: TTimeTargets | null };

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

/** Something that keeps a draft from being saved or published, and the section, question, option or step it is about. */
export type TProblem = {
  code: string;
  key?: string;
  /** Of a condition: the question that it asks about. */
  operand?: string;
};

export type TRequestType = TTypeSummary & {
  draft: TDraft;
  admins_can_read: boolean;
  /** Shown above the form, in this order. They apply at once. */
  help_links: TLink[];
  /** For the preview, which acts as if the reader filled in the form. */
  calendar?: TCalendar;
  my_departments?: string[];
};
