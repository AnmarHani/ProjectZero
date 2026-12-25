// SPDX-License-Identifier: AGPL-3.0-only

import { isolated, label as inLanguage } from "@/projectzero/i18n/label";
import type { TDraft, TProblem } from "../types";
import { questionsOf } from "./form-edit";

type TTranslate = (key: string, values?: Record<string, unknown>) => string;

/** What is wrong with a condition, as a code: `pz-conditions:problem.<code>`. */
const CODES = new Set(["operand_gone", "operand_later", "operand_type_changed"]);
export const isAboutCondition = ({ code }: TProblem) => CODES.has(code);

/** What is wrong with a condition in words, with the question and its place in the form. */
export function conditionProblem(problem: TProblem, { form, chain }: TDraft, language: string, t: TTranslate): string {
  const named = (texts: { en: string; ar: string } | undefined, nameless: string) =>
    isolated(inLanguage(texts ?? {}, language) || t(nameless));
  const sectionName = (title: { en: string; ar: string }) =>
    named(title, "pz-request-types:form.section_without_title");

  const where = () => {
    const step = chain.steps.findIndex(({ key }) => key === problem.key);
    if (step !== -1)
      return t("pz-conditions:problem.step", {
        number: step + 1,
        name: named(chain.steps[step].name, "pz-request-types:approval.no_name"),
      });
    const own = form.sections.find(({ key }) => key === problem.key);
    if (own) return t("pz-conditions:problem.section", { name: sectionName(own.title) });
    for (const { title, questions } of form.sections) {
      const question = questions.find(({ key }) => key === problem.key);
      if (question)
        return t("pz-conditions:problem.question", {
          name: named(question.label, "pz-request-types:form.question_without_text"),
          section: sectionName(title),
        });
    }
    return t("pz-conditions:problem.chain");
  };
  const operand = questionsOf(form).find(({ key }) => key === problem.operand);
  const names: Record<string, string> = {
    "@department": t("pz-conditions:requester_department"),
  };
  return t(`pz-conditions:problem.${problem.code}`, {
    where: where(),
    operand: names[problem.operand ?? ""] ?? named(operand?.label, "pz-request-types:form.question_without_text"),
  });
}
