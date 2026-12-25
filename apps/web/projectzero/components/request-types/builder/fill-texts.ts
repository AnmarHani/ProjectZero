// SPDX-License-Identifier: AGPL-3.0-only

import type { TFillPair, TSide } from "@/projectzero/ai/fill";
import type { TRequestType } from "../types";
import type { TTypeChange } from "./use-type-draft";

/** The keys of a question's two texts. Every other text goes by the key of what it names, or by "name". */
export const labelKey = (question: string) => `${question}:label`;
export const helpKey = (question: string) => `${question}:help`;

/** Every text of a request type that the Translate button can fill in, in both languages and on every tab. */
export const typeFillPairs = ({ name, draft: { form, chain } }: TRequestType): TFillPair[] => [
  { key: "name", about: "request_type", en: name.en, ar: name.ar },
  ...form.sections.flatMap((section) => [
    { key: section.key, about: "section" as const, ...section.title },
    ...section.questions.flatMap((question) => [
      { key: labelKey(question.key), about: "question" as const, ...question.label },
      { key: helpKey(question.key), about: "help" as const, context: question.label, ...question.help },
      ...question.options.map((option) => ({
        key: option.key,
        about: "option" as const,
        context: question.label,
        ...option.label,
      })),
    ]),
  ]),
  ...chain.steps.map((step) => ({ key: step.key, about: "step" as const, ...step.name })),
];

/** The change that writes one filled-in text into a request type. */
export const withTypeFilled = (type: TRequestType, key: string, side: TSide, text: string): TTypeChange => {
  if (key === "name") return { name: { en: type.name.en, ar: type.name.ar, [side]: text } };
  const put = <T extends { en: string; ar: string }>(texts: T) => ({ ...texts, [side]: text });
  const { form, chain } = type.draft;
  const sections = form.sections.map((section) => ({
    ...section,
    title: section.key === key ? put(section.title) : section.title,
    questions: section.questions.map((question) => ({
      ...question,
      label: labelKey(question.key) === key ? put(question.label) : question.label,
      help: helpKey(question.key) === key ? put(question.help) : question.help,
      options: question.options.map((option) =>
        option.key === key ? { ...option, label: put(option.label) } : option
      ),
    })),
  }));
  const steps = chain.steps.map((step) => (step.key === key ? { ...step, name: put(step.name) } : step));
  return { draft: { ...type.draft, form: { ...form, sections }, chain: { ...chain, steps } } };
};
