// SPDX-License-Identifier: AGPL-3.0-only

import type { TDraft, TTexts } from "../types";

/** `path` is "name", or the key of the section, question, option or step. `text` is what the other language says. */
export type TMissing = { path: string; text: string; missing: keyof TTexts };

/** Every text that is there in one language only. A text that is empty in both is not missing a translation. */
export const missingLanguage = ({ form, chain }: TDraft, name: TTexts): TMissing[] => {
  const found: TMissing[] = [];
  const check = (path: string, { en, ar }: TTexts) => {
    if (!en.trim() === !ar.trim()) return;
    found.push(en.trim() ? { path, text: en, missing: "ar" } : { path, text: ar, missing: "en" });
  };
  check("name", name);
  for (const section of form.sections) {
    check(section.key, section.title);
    for (const question of section.questions) {
      check(question.key, question.label);
      check(question.key, question.help);
      for (const option of question.options) check(option.key, option.label);
    }
  }
  for (const step of chain.steps) check(step.key, step.name);
  return found;
};
