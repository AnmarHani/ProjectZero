// SPDX-License-Identifier: AGPL-3.0-only

import { WITH_OPTIONS } from "../types";
import type { TFormDraft, TOption, TQuestion, TQuestionType, TSection } from "../types";

/** The server refuses more. */
export const MOST = { sections: 20, questions: 100, options: 50 };

/** A form as one list, in the order of the page: each section, then its questions. */
export type TRow = { key: string; section: TSection } | { key: string; question: TQuestion };

export type TStep = -1 | 1;

const texts = () => ({ en: "", ar: "" });
const newSection = (): TSection => ({ key: crypto.randomUUID(), title: texts(), questions: [] });
export const newOption = (): TOption => ({ key: crypto.randomUUID(), id: null, label: texts() });

export const rowsOf = ({ sections }: TFormDraft): TRow[] =>
  sections.flatMap((section) => [
    { key: section.key, section },
    ...section.questions.map((question) => ({ key: question.key, question })),
  ]);

export const questionsOf = ({ sections }: TFormDraft): TQuestion[] => sections.flatMap(({ questions }) => questions);

/** What a condition of a question or a section can ask about: what stands above it. */
export const questionsBefore = (form: TFormDraft, key: string): TQuestion[] => {
  const rows = rowsOf(form);
  return rows
    .slice(
      0,
      Math.max(
        rows.findIndex((row) => row.key === key),
        0
      )
    )
    .flatMap((row) => ("question" in row ? [row.question] : []));
};

/** The form after a row was dragged. A question goes where it was dropped. A section takes its questions along. */
export const fromRows = (rows: TRow[], moved: TRow): TFormDraft => {
  if ("section" in moved) return { sections: rows.flatMap((row) => ("section" in row ? [row.section] : [])) };
  const sections: TSection[] = [];
  const aboveAll: TQuestion[] = [];
  for (const row of rows) {
    if ("section" in row) sections.push({ ...row.section, questions: [] });
    else (sections.at(-1)?.questions ?? aboveAll).push(row.question);
  }
  sections[0].questions.unshift(...aboveAll);
  return { sections };
};

export const swap = <T>(list: T[], at: number, step: TStep): T[] | null => {
  const to = at + step;
  if (at < 0 || to < 0 || to >= list.length) return null;
  const next = [...list];
  [next[at], next[to]] = [next[to], next[at]];
  return next;
};

/** One place up or down, for the keyboard. Null when there is no further place. */
export const step = (form: TFormDraft, key: string, by: TStep): TFormDraft | null => {
  const section = form.sections.findIndex((one) => one.key === key);
  if (section !== -1) {
    const sections = swap(form.sections, section, by);
    return sections && { sections };
  }
  const rows = rowsOf(form);
  const at = rows.findIndex((row) => row.key === key);
  // The first row is the first section, and nothing stands above it.
  if (at + by === 0) return null;
  const next = swap(rows, at, by);
  return next && fromRows(next, rows[at]);
};

export const stepOption = (options: TOption[], key: string, by: TStep): TOption[] | null =>
  swap(
    options,
    options.findIndex((option) => option.key === key),
    by
  );

/** Below the selected question, or at the end of the selected section, or at the end of the form. */
export const addQuestion = (form: TFormDraft, type: TQuestionType, selected: string | null) => {
  const question: TQuestion = {
    key: crypto.randomUUID(),
    field_id: null,
    type,
    label: texts(),
    help: texts(),
    required: false,
    options: WITH_OPTIONS.has(type) ? [newOption(), newOption()] : [],
  };
  const sections = form.sections.length > 0 ? form.sections : [newSection()];
  const holds = ({ key, questions }: TSection) => key === selected || questions.some((one) => one.key === selected);
  const target = sections.find(holds) ?? sections[sections.length - 1];
  const below = target.questions.findIndex(({ key }) => key === selected);
  const at = below === -1 ? target.questions.length : below + 1;
  const questions = [...target.questions.slice(0, at), question, ...target.questions.slice(at)];
  return { key: question.key, form: changeSection({ sections }, target.key, { questions }) };
};

export const addSection = (form: TFormDraft) => {
  const section = newSection();
  return { key: section.key, form: { sections: [...form.sections, section] } };
};

export const changeSection = (form: TFormDraft, key: string, change: Partial<TSection>): TFormDraft => ({
  sections: form.sections.map((section) => (section.key === key ? { ...section, ...change } : section)),
});

export const changeQuestion = (form: TFormDraft, key: string, change: Partial<TQuestion>): TFormDraft => ({
  sections: form.sections.map((section) => ({
    ...section,
    questions: section.questions.map((question) => (question.key === key ? { ...question, ...change } : question)),
  })),
});

export const removeQuestion = (form: TFormDraft, key: string): TFormDraft => ({
  sections: form.sections.map((section) => ({
    ...section,
    questions: section.questions.filter((question) => question.key !== key),
  })),
});

/** Its questions move to the section above, or below the first one's heading. The last section stays. */
export const removeSection = (form: TFormDraft, key: string): TFormDraft => {
  const at = form.sections.findIndex((section) => section.key === key);
  if (at === -1 || form.sections.length === 1) return form;
  const { questions } = form.sections[at];
  const sections = form.sections.filter((section) => section.key !== key);
  const heir = Math.max(at - 1, 0);
  const own = sections[heir].questions;
  sections[heir] = { ...sections[heir], questions: at === 0 ? [...questions, ...own] : [...own, ...questions] };
  return { sections };
};

/** The form on the page, with the IDs the server gave to what it saved. Later changes on the page stay. */
export const withIds = (form: TFormDraft, saved: TFormDraft): TFormDraft => {
  const questions = new Map(questionsOf(saved).map((question) => [question.key, question]));
  return {
    sections: form.sections.map((section) => ({
      ...section,
      questions: section.questions.map((question) => {
        const twin = questions.get(question.key);
        if (!twin) return question;
        const ids = new Map(twin.options.map(({ key, id }) => [key, id]));
        return {
          ...question,
          field_id: twin.field_id,
          // The server chose the currency when nobody did.
          ...(twin.config && { config: question.config ?? twin.config }),
          options: question.options.map((option) => ({ ...option, id: ids.get(option.key) ?? option.id })),
        };
      }),
    })),
  };
};
