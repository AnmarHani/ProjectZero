// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { GitBranchOutline, GripOutline } from "@makeplane/propel/icons";
import { Sortable } from "@plane/blocks/common";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { label as inLanguage } from "@/projectzero/i18n/label";
import type { TFormDraft, TQuestion, TSection } from "../types";
import { fromRows, removeSection, rowsOf, step } from "./form-edit";
import type { TRow } from "./form-edit";
import { MoveMenu } from "./move-menu";
import { QUESTION_ICONS } from "./question-types";

type Props = {
  form: TFormDraft;
  language: string;
  selected: string | null;
  onSelect: (key: string) => void;
  onChange: (form: TFormDraft) => void;
  onRemove: (question: TQuestion) => void;
  /** Keys of questions and options the server refused. */
  refused: Set<string>;
  readOnly: boolean;
};

/** The form as a list of sections and questions. A row opens in the pane beside it. */
export function QuestionList(props: Props) {
  const { form, language, selected, onSelect, onChange, onRemove, refused, readOnly } = props;
  const { t } = useTranslation();

  const menuOf = (key: string, name: string, remove: { label: string; onClick: () => void } | null) => {
    const up = step(form, key, -1);
    const down = step(form, key, 1);
    return (
      <MoveMenu
        label={t("pz-request-types:more", { name })}
        onUp={up && (() => onChange(up))}
        onDown={down && (() => onChange(down))}
        remove={remove}
      />
    );
  };

  const row = (key: string, content: ReactNode, menu: ReactNode, className: string) => (
    <div
      className={cn(
        "group flex items-center gap-1 rounded-md pe-1.5",
        !readOnly && "cursor-grab hover:bg-layer-transparent-hover",
        className,
        key === selected && !readOnly && "border-accent-strong bg-accent-subtle hover:bg-accent-subtle"
      )}
    >
      {!readOnly && <Icon icon={GripOutline} tint="placeholder" />}
      {readOnly ? (
        <div className="flex min-w-0 flex-1 items-center gap-2 py-2">{content}</div>
      ) : (
        <button
          type="button"
          aria-current={key === selected}
          onClick={() => onSelect(key)}
          className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-xs py-2 text-start outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
        >
          {content}
        </button>
      )}
      {!readOnly && menu}
    </div>
  );

  const conditional = (
    <span className="flex shrink-0" title={t("pz-conditions:only_when")}>
      <Icon icon={GitBranchOutline} tint="tertiary" />
      <span className="sr-only">{t("pz-conditions:only_when")}</span>
    </span>
  );

  const sectionRow = (section: TSection) => {
    const title = inLanguage(section.title, language);
    const name = title || t("pz-request-types:form.section_without_title");
    return row(
      section.key,
      <>
        <span className={cn("truncate text-body-sm-semibold", title ? "text-primary" : "text-placeholder")}>
          <bdi>{name}</bdi>
        </span>
        {section.only_when && conditional}
      </>,
      menuOf(
        section.key,
        name,
        form.sections.length > 1
          ? {
              label: t("pz-request-types:form.remove_section"),
              onClick: () => onChange(removeSection(form, section.key)),
            }
          : null
      ),
      "mt-3 border border-transparent ps-1.5"
    );
  };

  const questionRow = (question: TQuestion) => {
    const text = inLanguage(question.label, language);
    const name = text || t("pz-request-types:form.question_without_text");
    const isRefused = [question, ...question.options].some(({ key }) => refused.has(key));
    return row(
      question.key,
      <>
        <Icon icon={QUESTION_ICONS[question.type]} tint="tertiary" />
        <span className={cn("min-w-0 truncate text-body-xs-medium", text ? "text-primary" : "text-placeholder")}>
          <bdi>{name}</bdi>
        </span>
        {question.required && (
          <span className="text-body-xs-medium text-danger-primary">
            <span aria-hidden>*</span>
            <span className="sr-only">{t("pz-request-types:form.required")}</span>
          </span>
        )}
        {question.only_when && conditional}
        <span className="ms-auto shrink-0 text-caption-md-regular text-tertiary">
          {t(`pz-request-types:type.${question.type}`)}
        </span>
      </>,
      menuOf(question.key, name, { label: t("common.actions.delete"), onClick: () => onRemove(question) }),
      cn("mt-1.5 border bg-surface-1 ps-1.5", isRefused ? "border-danger-strong" : "border-subtle")
    );
  };

  const render = (one: TRow) => ("section" in one ? sectionRow(one.section) : questionRow(one.question));
  const rows = rowsOf(form);

  if (readOnly) return rows.map((one) => <div key={one.key}>{render(one)}</div>);
  return (
    <Sortable<TRow>
      data={rows}
      keyExtractor={({ key }) => key}
      onChange={(next, moved) => moved && onChange(fromRows(next, moved))}
      render={render}
    />
  );
}
