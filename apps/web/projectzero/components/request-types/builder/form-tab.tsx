// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { AddOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import type { TFormDraft, TQuestion } from "../types";
import { conditionProblem, isAboutCondition } from "./condition-problems";
import {
  addQuestion,
  addSection,
  changeQuestion,
  changeSection,
  MOST,
  questionsBefore,
  questionsOf,
  removeQuestion,
} from "./form-edit";
import { OnlyWhen } from "./only-when";
import { QuestionEditor, SectionEditor } from "./question-editor";
import { QuestionList } from "./question-list";
import { QUESTION_TYPES } from "./question-types";
import type { TBuilderTabProps } from "./tabs";

/** The types of question, the form, and the selected question side by side. */
export function FormTab({ type, change, language, problems, readOnly }: TBuilderTabProps) {
  const { t, currentLocale } = useTranslation();
  const [selected, setSelected] = useState<string | null>(null);
  const [removing, setRemoving] = useState<TQuestion | null>(null);

  const { form } = type.draft;
  const questions = questionsOf(form);
  const question = questions.find(({ key }) => key === selected);
  const section = form.sections.find(({ key }) => key === selected);
  const isFull = questions.length >= MOST.questions;
  const wrong = problems.find((problem) => problem.key === selected && isAboutCondition(problem));
  const refused = new Set(problems.flatMap(({ key }) => key ?? []));

  const save = (next: TFormDraft) => change({ draft: { ...type.draft, form: next } });
  const add = ({ form: next, key }: { form: TFormDraft; key: string }) => {
    save(next);
    setSelected(key);
  };
  const remove = (one: TQuestion) => {
    save(removeQuestion(form, one.key));
    setRemoving(null);
  };

  const list = (
    <QuestionList
      form={form}
      language={language}
      selected={selected}
      onSelect={setSelected}
      onChange={save}
      // Only a question that people may have answered is worth asking about.
      onRemove={(one) => (type.version !== null && one.field_id ? setRemoving(one) : remove(one))}
      refused={refused}
      readOnly={readOnly}
    />
  );

  if (readOnly)
    return (
      <div className="flex flex-col gap-3">
        <p className="rounded-md bg-layer-1 p-3 text-body-xs-regular text-secondary">
          {t("pz-request-types:form.larger_screen")}
        </p>
        {list}
      </div>
    );

  return (
    <div className="flex min-h-0 flex-1 gap-6">
      <section aria-labelledby="pz-add-question" className="flex w-44 shrink-0 flex-col gap-1 overflow-y-auto pb-10">
        <h2 id="pz-add-question" className="mb-1 text-body-xs-medium text-secondary">
          {t("pz-request-types:form.add_question")}
        </h2>
        {QUESTION_TYPES.map(([key, glyph]) => (
          <button
            key={key}
            type="button"
            disabled={isFull}
            onClick={() => add(addQuestion(form, key, selected))}
            className="flex cursor-pointer items-center gap-2 rounded-md border border-subtle bg-surface-1 px-2.5 py-2 text-start text-body-xs-medium text-primary outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong disabled:cursor-not-allowed disabled:text-disabled"
          >
            <Icon icon={glyph} tint="tertiary" />
            {t(`pz-request-types:type.${key}`)}
          </button>
        ))}
        {isFull && (
          <p className="text-caption-md-regular text-tertiary">
            {t("pz-request-types:form.full", { count: MOST.questions })}
          </p>
        )}
      </section>

      <section aria-label={t("pz-request-types:tab.form")} className="min-w-0 flex-1 overflow-y-auto pb-10">
        {questions.length === 0 && form.sections.length === 0 ? (
          <EmptyStateCompact
            assetKey="template"
            title={t("pz-request-types:form.empty")}
            rootClassName="rounded-lg border border-dashed border-strong py-16"
          />
        ) : (
          <>
            {list}
            <div className="mt-4">
              <Button
                variant="ghost"
                size="md"
                stretch="auto"
                icon={<Icon icon={AddOutline} />}
                label={t("pz-request-types:form.add_section")}
                disabled={form.sections.length >= MOST.sections}
                onClick={() => add(addSection(form))}
              />
            </div>
          </>
        )}
      </section>

      <aside
        aria-label={t("pz-request-types:form.details")}
        className="w-80 shrink-0 overflow-y-auto border-s border-subtle ps-6 pb-10"
      >
        {question && (
          <QuestionEditor
            key={question.key}
            language={language}
            value={question}
            onChange={(values) => save(changeQuestion(form, question.key, values))}
          />
        )}
        {section && (
          <SectionEditor
            key={section.key}
            language={language}
            value={section}
            onChange={(values) => save(changeSection(form, section.key, values))}
          />
        )}
        {(question || section) && (
          <div className="mt-4">
            <OnlyWhen
              key={selected}
              what={question ? "question" : "section"}
              value={(question ?? section)?.only_when}
              onChange={(only_when) =>
                save(
                  question
                    ? changeQuestion(form, question.key, { only_when })
                    : changeSection(form, section!.key, { only_when })
                )
              }
              offered={questionsBefore(form, selected!)}
              all={questions}
              language={language}
              error={wrong && conditionProblem(wrong, type.draft, currentLocale, t)}
            />
          </div>
        )}
        {!question && !section && (
          <p className="text-body-xs-regular text-tertiary">{t("pz-request-types:form.nothing_selected")}</p>
        )}
      </aside>

      <ConfirmDialog
        isOpen={!!removing}
        isSubmitting={false}
        title={t("pz-request-types:form.delete_question.title")}
        content={t("pz-request-types:form.delete_question.text")}
        primaryButtonText={{ default: t("common.delete") }}
        handleClose={() => setRemoving(null)}
        handleSubmit={async () => {
          if (removing) remove(removing);
        }}
      />
    </div>
  );
}
