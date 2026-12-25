// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  AddOutline,
  ChevronDownOutline,
  ChevronUpOutline,
  CopyOutline,
  DeleteOutline,
  FilterOutline,
  SettingsOutline,
} from "@makeplane/propel/icons";
import { getDirection, LanguageScope, useTranslation } from "@plane/i18n";
import type { TLanguage } from "@plane/i18n";
import { cn } from "@plane/utils";
import { AnswerField } from "../answer-field";
import { formService, pictureUrl } from "../form.service";
import { Shape } from "../shapes";
import type { TItem, TItemType } from "../types";
import { useRefusal } from "../use-forms";
import { focusSoon, GrowingText } from "./growing-text";
import { Options, TableLists } from "./lists";
import { TypePicker } from "./type-picker";

export type TItemActions = {
  select: (id: string | null) => void;
  change: (id: string, change: Partial<TItem>, step?: string) => void;
  retype: (id: string, type: TItemType) => void;
  copy: (id: string) => void;
  remove: (id: string) => void;
  move: (id: string, by: -1 | 1) => void;
  add: (after: string | null, type: TItemType) => void;
  openSettings: () => void;
};

type Props = {
  formId: string;
  item: TItem;
  isFirst: boolean;
  isLast: boolean;
  isSelected: boolean;
  isQuiz: boolean;
  /** What keeps it from being published, in words. */
  problems: string[];
  /** The language of the person who edits, which is not always that of the form. */
  language: TLanguage;
  actions: TItemActions;
};

const NOTHING = { names: {}, onName: () => {} };

/** One question where it will stand, with everything about it that can be written in place. */
export function ItemCard({ formId, item, isFirst, isLast, isSelected, isQuiz, problems, language, actions }: Props) {
  const { t } = useTranslation();
  const { id, type } = item;
  const isSection = type === "section";
  const change = (next: Partial<TItem>, step?: string) => actions.change(id, next, step && `${id}.${step}`);
  const first = (item.options ?? item.rows)?.[0]?.id;
  return (
    // Its fields and buttons are reached with every key. A click beside them chooses the question too.
    // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions
    <div
      data-item={id}
      className={cn(
        "relative -mx-5 rounded-xl border-2 px-5 pt-4 pb-4 transition-colors @2xl:-mx-6 @2xl:px-6",
        isSelected
          ? "border-accent-strong bg-surface-1 shadow-raised-200"
          : problems.length
            ? "border-danger-strong"
            : "cursor-pointer border-transparent hover:border-subtle"
      )}
      onClick={() => !isSelected && actions.select(id)}
      onFocus={() => !isSelected && actions.select(id)}
    >
      <div className={cn("flex flex-col gap-4", isSection && "border-t-4 border-accent-strong pt-4")}>
        <div className="flex flex-col gap-1">
          <GrowingText
            data-title
            aria-label={t(`pz-questionnaires:edit.${isSection ? "section_title" : "question"}`)}
            placeholder={t(`pz-questionnaires:edit.${isSection ? "section_title" : "question"}`)}
            className={cn(isSection ? "text-h3-semibold" : "text-h4-semibold")}
            maxLength={1000}
            value={item.title}
            onChange={(title) => change({ title }, "title")}
            onEnter={() => focusSoon(first ? `[data-option="${first}"]` : `[data-item="${id}"] [data-help]`)}
            end={item.required && <span className="ms-1 text-danger-primary">*</span>}
          />
          {(isSelected || item.help) && (
            <GrowingText
              data-help
              aria-label={t(`pz-questionnaires:edit.${isSection ? "section_text" : "help"}`)}
              placeholder={t(`pz-questionnaires:edit.${isSection ? "section_text" : "help"}`)}
              className="text-body-md-regular text-secondary"
              maxLength={isSection ? 10_000 : 2000}
              value={item.help}
              onChange={(help) => change({ help }, "help")}
            />
          )}
        </div>
        {isSection ? (
          <Picture formId={formId} item={item} isSelected={isSelected} onChange={change} />
        ) : item.options ? (
          <Options item={item} isSelected={isSelected} isQuiz={isQuiz} onChange={change} />
        ) : type === "table" ? (
          <TableLists item={item} isSelected={isSelected} onChange={change} />
        ) : (
          // As it will look. It is answered on the page, or in the trial.
          <div inert className="pointer-events-none">
            <AnswerField item={item} value={undefined} onChange={() => {}} labelledBy="" remote={NOTHING} />
          </div>
        )}
        {problems.map((problem) => (
          <p key={problem} role="alert" className="text-body-sm-medium text-danger-primary">
            {problem}
          </p>
        ))}
      </div>
      <LanguageScope language={language}>
        <Bar
          item={item}
          isFirst={isFirst}
          isLast={isLast}
          isSelected={isSelected}
          language={language}
          actions={actions}
        />
      </LanguageScope>
    </div>
  );
}

type TBar = Pick<Props, "item" | "isFirst" | "isLast" | "isSelected" | "language" | "actions">;

/** What can be done with the question, in the language of the person. */
function Bar({ item, isFirst, isLast, isSelected, language, actions }: TBar) {
  const { t } = useTranslation();
  const { id, type } = item;
  const hasRule = !!item.show_if || !!item.end_if;
  if (!isSelected)
    return hasRule ? (
      <span dir={getDirection(language)} className="mt-3 flex items-center gap-1.5 text-body-xs-regular text-tertiary">
        <Icon icon={FilterOutline} size="sm" tint="tertiary" />
        {t(item.show_if ? "pz-questionnaires:edit.has_rule" : "pz-questionnaires:edit.has_end")}
      </span>
    ) : null;
  const buttons = [
    { key: "up", icon: ChevronUpOutline, disabled: isFirst, onClick: () => actions.move(id, -1) },
    { key: "down", icon: ChevronDownOutline, disabled: isLast, onClick: () => actions.move(id, 1) },
    { key: "copy", icon: CopyOutline, disabled: false, onClick: () => actions.copy(id) },
    { key: "delete", icon: DeleteOutline, disabled: false, onClick: () => actions.remove(id) },
  ];
  return (
    <div
      dir={getDirection(language)}
      className="mt-5 flex flex-wrap items-center gap-x-2 gap-y-2 border-t border-subtle pt-3"
    >
      <TypePicker
        current={type}
        onPick={(next) => actions.retype(id, next)}
        trigger={
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            icon={<Shape type={type} className="size-4 text-accent-primary" />}
            label={t(`pz-questionnaires:type.${type}`)}
            aria-label={t("pz-questionnaires:edit.type", { type: t(`pz-questionnaires:type.${type}`) })}
          />
        }
      />
      {type !== "section" && (
        <Button
          variant={item.required ? "primary" : "secondary"}
          size="md"
          stretch="auto"
          aria-pressed={!!item.required}
          label={t("pz-questionnaires:set.required")}
          onClick={() => actions.change(id, { required: !item.required })}
        />
      )}
      <span className="ms-auto flex items-center">
        {buttons.map(({ key, icon, disabled, onClick }) => (
          <IconButton
            key={key}
            variant="ghost"
            size="md"
            disabled={disabled}
            aria-label={t(`pz-questionnaires:edit.${key}`)}
            title={t(`pz-questionnaires:edit.${key}`)}
            icon={<Icon icon={icon} />}
            onClick={onClick}
          />
        ))}
        <span className="@3xl/editor:hidden">
          <IconButton
            variant="ghost"
            size="md"
            aria-label={t("pz-questionnaires:edit.settings")}
            icon={<Icon icon={SettingsOutline} />}
            onClick={actions.openSettings}
          />
        </span>
      </span>
      {!isLast && (
        <span className="absolute inset-x-0 -bottom-4.5 z-10 mx-auto w-fit">
          <TypePicker
            onPick={(next) => actions.add(id, next)}
            trigger={
              <IconButton
                variant="primary"
                size="md"
                aria-label={t("pz-questionnaires:edit.add_here")}
                title={t("pz-questionnaires:edit.add_here")}
                icon={<Icon icon={AddOutline} />}
              />
            }
          />
        </span>
      )}
    </div>
  );
}

type TPicture = {
  formId: string;
  item: TItem;
  isSelected: boolean;
  onChange: (change: Partial<TItem>) => void;
};

function Picture({ formId, item, isSelected, onChange }: TPicture) {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const input = useRef<HTMLInputElement>(null);
  const [isBusy, setIsBusy] = useState(false);
  const add = async (file?: File) => {
    if (!file) return;
    setIsBusy(true);
    try {
      onChange({ picture: (await formService.addPicture(formId, file)).id });
    } catch (error) {
      refuse(error);
    }
    setIsBusy(false);
  };
  return (
    <>
      {item.picture && (
        <img src={pictureUrl(formId, item.picture)} alt="" className="max-h-96 w-full rounded-lg object-contain" />
      )}
      {isSelected && (
        <div className="flex gap-2">
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            loading={isBusy}
            label={t(`pz-questionnaires:edit.${item.picture ? "other_picture" : "add_picture"}`)}
            onClick={() => input.current?.click()}
          />
          {item.picture && (
            <Button
              variant="ghost"
              size="md"
              stretch="auto"
              label={t("pz-questionnaires:edit.no_picture")}
              onClick={() => onChange({ picture: null })}
            />
          )}
          <input
            ref={input}
            type="file"
            hidden
            accept="image/png,image/jpeg,image/webp"
            onChange={({ target }) => {
              void add(target.files?.[0]);
              target.value = "";
            }}
          />
        </div>
      )}
    </>
  );
}
