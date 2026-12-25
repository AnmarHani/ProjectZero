// SPDX-License-Identifier: AGPL-3.0-only

import type { TLanguage } from "@plane/i18n";
import type { TBrand } from "@plane/utils";
import type { TEntry } from "@/projectzero/services/access.service";

/* The server checks all of this again (`forms/definition.py`), and refuses a key that is not here. */

export type TQuestionType =
  | "short_text"
  | "long_text"
  | "choice"
  | "choices"
  | "dropdown"
  | "yes_no"
  | "number"
  | "date"
  | "time"
  | "scale"
  | "stars"
  | "ranking"
  | "table"
  | "email"
  | "phone"
  | "link"
  | "file"
  | "person";
export type TItemType = TQuestionType | "section";

export type TOption = { id: string; label: string };
export type TOp = "answered" | "empty" | "is" | "is_not" | "contains" | "at_least" | "at_most";
export type TOperand = string | number | boolean | string[] | null;
export type TCondition = { question: string; op: TOp; value: TOperand };
export type TRule = { match: "all" | "any"; conditions: TCondition[] };

/** A question or a section. Which of the later settings one has depends on its type. */
export type TItem = {
  id: string;
  type: TItemType;
  title: string;
  help: string;
  show_if: TRule | null;
  end_if?: TRule | null;
  required?: boolean;
  options?: TOption[];
  other?: boolean;
  rows?: TOption[];
  columns?: TOption[];
  several?: boolean;
  shortest?: number | null;
  longest?: number | null;
  pattern?: "letters" | "digits" | "letters_digits" | null;
  /** The least and the most: a number, a day, or how many options may be chosen. */
  low?: number | string | null;
  high?: number | string | null;
  low_label?: string;
  high_label?: string;
  whole?: boolean;
  most?: number;
  kinds?: "any" | "images" | "documents";
  picture?: string | null;
  right?: string[] | boolean | number | null;
  points?: number;
};

export type TDefinition = {
  title: string;
  description: string;
  language: TLanguage;
  color: string | null;
  paging: "all" | "one";
  quiz: "at_once" | "later" | null;
  end: { text: string; url: string };
  items: TItem[];
};

/** An option by its id, or one's own text. */
export type TChosen = string | { other: string };
export type TValue = string | number | boolean | TChosen | TChosen[] | Record<string, string | string[]>;
export type TValues = Record<string, TValue | undefined>;

export type TPhase = "draft" | "early" | "open" | "late" | "full" | "closed";
export type TWho = "anybody" | "signed_in" | "chosen";
export type TSettings = {
  who: TWho;
  anonymous: boolean;
  once: boolean;
  change: boolean;
  opens_at: string | null;
  closes_at: string | null;
  most: number | null;
  closed_text: string;
  copy: boolean;
  notify: "off" | "each" | "daily";
};

export type TDrawing = { type: TItemType; title: string; options: number }[];
type TPerson = { id: string; display_name: string };

export type TFormRow = {
  id: string;
  name: string;
  state: TPhase;
  answers: number;
  who: TWho;
  anonymous: boolean;
  owner: TPerson | null;
  is_mine: boolean;
  can_edit: boolean;
  owner_gone: boolean;
  is_shared: boolean;
  language: TLanguage;
  color: string | null;
  drawing: TDrawing;
  updated_at: string;
};

export type TForm = TFormRow & {
  draft: TDefinition;
  /** How the draft looks. */
  look: TLook;
  revision: number;
  version: number | null;
  /** The draft is not what people see. */
  is_changed: boolean;
  settings: TSettings;
  lists: { edit: TEntry[]; read: TEntry[]; answer: TEntry[] };
  address: string;
  /** What the organization allows. */
  public_forms: boolean;
  results_shown: boolean;
  reminded_at: string | null;
  /** How many people were asked and have not answered. */
  waiting: number;
  most_bytes: number;
  /** Set while its answers come from Google Forms. */
  google: {
    keeps_on: boolean;
    checked_at: string | null;
    problem: { code: string; message: string } | null;
    /** The questions were changed here, so those at Google no longer count. */
    is_changed_here: boolean;
  } | null;
};

export type TExample = {
  key: string;
  icon: string;
  name: string;
  about: string;
  questions: number;
  drawing: TDrawing;
};

/** What keeps a form from being published. `item` is null when it is about the form itself. */
export type TProblem = { item: string | null; code: string };

export type TResult = {
  score: number;
  most: number;
  questions: Record<string, { right: boolean; points: number; answer: TItem["right"] }>;
  items: TItem[];
  values: TValues;
};

/** What stands on the page of a form for whoever answers it. */
export type TPublicForm = Omit<TDefinition, "color" | "end">;
export type TAsked = {
  form: TPublicForm;
  version: number;
  keeps: "nothing" | "that_you_answered" | "name" | "no_name";
  /** Whose name stands beside the answers, if any does. */
  name: string | null;
  once: boolean;
  may_change: boolean;
  copy_to: string | null;
  needs_proof: boolean;
};
/** `color` is null for the organization's own. */
export type TLook = { color: string | null; tokens: TBrand["tokens"] };
export type TPage =
  | ({ state: "open" } & TLook & TAsked)
  | { state: "closed"; text: string }
  | ({
      state: "answered";
      title: string;
      language: TLanguage;
      result?: TResult;
      mine?: TValues;
      files?: Record<string, string>;
    } & TLook &
      Partial<TAsked>);
export type TEnd = { text: string; url: string; copied: boolean; may_change: boolean; result?: TResult };

export type TBar = { key: string | number | boolean; label?: string; count: number; from?: number; to?: number };
export type TQuestionSummary = {
  id: string;
  type: TItemType;
  title: string;
  /** Still in the form as people see it now. */
  asked: boolean;
  answers: number;
  bars?: TBar[];
  unit?: "hour" | "day" | "month" | "year";
  average?: number | null;
  middle?: number;
  least?: number;
  most?: number;
  sum?: number;
  nps?: { score: number; promoters: number; passives: number; detractors: number };
  ranked?: { key: string; label: string; place: number | null; first: number }[];
  columns?: { key: string; label: string }[];
  rows?: { key: string; label: string; counts: number[] }[];
  texts?: string[];
  files?: { id: string; name: string }[];
  total?: number;
};
export type TSummary = {
  count: number;
  /** Counted, and shown when five of them have come together. Only of an anonymous form. */
  waiting: number;
  /** Too few to show without telling who wrote them. */
  hidden: boolean;
  first?: string;
  last?: string;
  seconds?: number | null;
  score?: { average: number; most: number; bars: TBar[] } | null;
  questions: TQuestionSummary[];
};

export type TAnswer = {
  id: string;
  version: number;
  day: string;
  sent_at: string | null;
  changed_at: string | null;
  seconds: number | null;
  person: TPerson | null;
  score: number | null;
  out_of?: number;
  right?: Record<string, boolean>;
  values: Record<string, { value: TValue; text: string }>;
  files: { id: string; name: string }[];
};
export type TAnswers = { count: number; hidden: boolean; results: TAnswer[] };
export type TFilters = { question?: string; value?: string; from?: string; to?: string; q?: string };
