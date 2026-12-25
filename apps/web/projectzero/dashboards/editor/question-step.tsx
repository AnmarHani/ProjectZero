// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { InputField } from "@makeplane/propel/components/input-field";
import { ChevronDownOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { WidgetDrawing } from "../drawing";
import { matchesQuestion, questionKeys, questions } from "../question-presets";
import type { TWidgetDraft } from "../question-presets";
import type { TCardKind, TCardSpec } from "../types";
import { Step } from "./choice";
import { drawingOf, QUESTION_KEYS } from "./questions";
import type { TQuestion } from "./questions";

const CARD = cn(
  "flex min-w-0 cursor-pointer items-center rounded-lg border text-start transition-colors outline-none",
  "hover:border-strong hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong"
);

type Props = {
  question: TQuestion | null;
  onQuestion: (question: TQuestion) => void;
  onExample: (kind: TCardKind, draft: TWidgetDraft) => void;
};

/** The first step. Once it is answered only the answer is left, so the next steps are in sight. */
export function QuestionStep({ question, onQuestion, onExample }: Props) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(!question);
  const change = useRef<HTMLButtonElement>(null);
  const first = useRef<HTMLButtonElement>(null);
  const isFirstDraw = useRef(true);
  // The button that was pressed is gone, so the focus goes to what stands there now.
  useEffect(() => {
    if (!isFirstDraw.current || isOpen) (isOpen ? first : change).current?.focus();
    isFirstDraw.current = false;
  }, [isOpen]);

  if (question && !isOpen)
    return (
      <Step title={t("pz-dashboards:editor.steps.what")}>
        <button
          ref={change}
          type="button"
          onClick={() => setIsOpen(true)}
          className={cn(CARD, "gap-3 border-subtle bg-layer-1 p-2")}
        >
          <WidgetDrawing {...drawingOf(question)} className="h-9 w-16" />
          <span className="min-w-0 flex-1 text-body-sm-medium text-primary">
            {t(`pz-dashboards:editor.questions.${question}`)}
          </span>
          <span className="shrink-0 pe-1 text-body-xs-medium text-accent-primary">
            {t("pz-dashboards:editor.change")}
          </span>
        </button>
      </Step>
    );

  return (
    <Step title={t("pz-dashboards:editor.steps.what")}>
      <div className="grid grid-cols-2 gap-2">
        {QUESTION_KEYS.map((key, index) => (
          <button
            key={key}
            ref={index === 0 ? first : undefined}
            type="button"
            aria-pressed={key === question}
            onClick={() => {
              onQuestion(key);
              setIsOpen(false);
            }}
            className={cn(
              CARD,
              "flex-col items-stretch gap-2 p-2",
              key === question ? "border-accent-strong bg-accent-subtle" : "border-subtle bg-layer-1"
            )}
          >
            <WidgetDrawing {...drawingOf(key)} className="h-12 w-full rounded-md bg-layer-2" />
            <span className="text-body-xs-medium text-primary">{t(`pz-dashboards:editor.questions.${key}`)}</span>
          </button>
        ))}
      </div>
      <Examples
        onChoose={(kind, draft) => {
          onExample(kind, draft);
          setIsOpen(false);
        }}
      />
    </Step>
  );
}

function Examples({ onChoose }: { onChoose: Props["onExample"] }) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState("");
  const found = questionKeys
    .map((key) => ({
      key,
      kind: questions[key].kind,
      spec: questions[key].spec as TCardSpec,
      title: t(`pz-dashboards:presets.${key}.question`),
      scope: t(`pz-dashboards:presets.${key}.scope`),
    }))
    .filter(({ title, scope, spec }) =>
      matchesQuestion(query, title, scope, t(`pz-dashboards:editor.sources.${spec.source}`))
    );
  return (
    <div className="flex flex-col gap-2">
      <Button
        variant="ghost"
        size="md"
        stretch="full"
        aria-expanded={isOpen}
        label={t("pz-dashboards:presets.examples")}
        icon={<Icon icon={ChevronDownOutline} />}
        onClick={() => setIsOpen((before) => !before)}
      />
      {isOpen && (
        <>
          <InputField
            type="search"
            size="md"
            orientation="vertical"
            label={t("pz-dashboards:presets.search")}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          {!found.length && (
            <p role="status" className="text-body-xs-regular text-secondary">
              {t("pz-dashboards:presets.none")}
            </p>
          )}
          <ul className="flex flex-col gap-1">
            {found.map(({ key, kind, spec, title, scope }) => (
              <li key={key}>
                <button
                  type="button"
                  title={scope}
                  onClick={() => onChoose(kind, { title, spec })}
                  className={cn(CARD, "w-full gap-3 border-transparent p-1.5")}
                >
                  <WidgetDrawing
                    kind={kind}
                    display={spec.display}
                    group={spec.group_by?.key}
                    className="h-9 w-16 rounded-md bg-layer-2"
                  />
                  <span className="min-w-0 text-body-xs-regular text-primary">{title}</span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
