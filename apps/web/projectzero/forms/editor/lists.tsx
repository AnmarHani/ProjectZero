// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import type { ReactNode } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline, TickOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { GripRow } from "@/projectzero/components/grip-row";
import { moveItem, newOption, pasteOptions, splice } from "../edit";
import type { TItem, TOption } from "../types";
import { focusSoon } from "./growing-text";

type TList = {
  value: TOption[];
  onChange: (value: TOption[], step?: string) => void;
  most: number;
  isSelected: boolean;
  /** Drawn before each line, as it will be on the page. */
  mark?: (index: number) => ReactNode;
  after?: (option: TOption) => ReactNode;
  /** The name of one line, for who cannot see its place. */
  nameOf: (index: number) => string;
  add: string;
  more?: ReactNode;
};

/** Lines that are written one after the other: Enter begins the next, and Backspace in an empty one takes it away. */
export function OptionList({ value, onChange, most, isSelected, mark, after, nameOf, add, more }: TList) {
  const { t } = useTranslation();
  const list = useId();
  const select = (id?: string) => id && focusSoon(`[data-option="${id}"]`);
  const insert = (at: number) => {
    if (value.length >= most) return;
    const fresh = newOption();
    onChange(splice(value, at, 0, fresh));
    select(fresh.id);
  };
  const move = (from: number, to: number) => {
    const next = moveItem(value, from, to);
    onChange(next);
    select(value[from].id);
  };
  const remove = (at: number) => {
    onChange(splice(value, at, 1));
    select((value[at - 1] ?? value[at + 1])?.id);
  };
  const keys = (event: React.KeyboardEvent<HTMLInputElement>, at: number) => {
    if (event.nativeEvent.isComposing || event.ctrlKey || event.metaKey) return;
    const isStep = event.key === "ArrowUp" || event.key === "ArrowDown";
    if (event.key === "Enter") insert(at + 1);
    else if (event.key === "Backspace" && !value[at].label && value.length > 1) remove(at);
    else if (isStep && event.altKey) move(at, at + (event.key === "ArrowUp" ? -1 : 1));
    else if (isStep) select(value[at + (event.key === "ArrowUp" ? -1 : 1)]?.id);
    else return;
    event.preventDefault();
    // Alt and an arrow would move the whole question too.
    event.stopPropagation();
  };
  return (
    // The grips stand beside the page, so that nothing moves when a question is chosen.
    <div className={cn("-ms-5 flex flex-col gap-1", !isSelected && "[&_.cursor-grab]:invisible")}>
      {value.map((option, at) => (
        <GripRow
          key={option.id}
          listId={list}
          index={at}
          onDrop={(from, edge) => {
            const before = at + (edge === "bottom" ? 1 : 0);
            move(from, from < before ? before - 1 : before);
          }}
        >
          <div className="flex min-h-11 min-w-0 flex-1 items-center gap-3 rounded-lg border-2 border-subtle bg-surface-1 px-3 focus-within:border-accent-strong">
            {mark?.(at)}
            <input
              type="text"
              data-option={option.id}
              aria-label={nameOf(at)}
              placeholder={nameOf(at)}
              maxLength={500}
              className="min-w-0 flex-1 bg-transparent py-2 text-body-md-regular text-primary outline-none placeholder:text-placeholder"
              value={option.label}
              onChange={({ target }) =>
                onChange(
                  value.map((one) => (one === option ? { ...one, label: target.value } : one)),
                  option.id
                )
              }
              onKeyDown={(event) => keys(event, at)}
              onPaste={(event) => {
                const next = pasteOptions(value, at, event.clipboardData.getData("text"), most);
                if (!next) return;
                event.preventDefault();
                onChange(next);
              }}
            />
            {after?.(option)}
            {isSelected && (
              <IconButton
                variant="ghost"
                size="sm"
                disabled={value.length < 2}
                aria-label={t("pz-questionnaires:edit.remove", { name: option.label || nameOf(at) })}
                icon={<Icon icon={CloseOutline} tint="tertiary" />}
                onClick={() => remove(at)}
              />
            )}
          </div>
        </GripRow>
      ))}
      {isSelected && (
        <div className="flex flex-wrap items-center gap-x-4 ps-3">
          {value.length < most && <Add label={add} onClick={() => insert(value.length)} />}
          {more}
        </div>
      )}
    </div>
  );
}

const Add = ({ label, onClick }: { label: string; onClick: () => void }) => (
  <button
    type="button"
    className="min-h-10 cursor-pointer rounded-md px-2 text-body-sm-medium text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
    onClick={onClick}
  >
    {label}
  </button>
);

type TProps = {
  item: TItem;
  isSelected: boolean;
  isQuiz: boolean;
  onChange: (change: Partial<TItem>, step?: string) => void;
};

/** The options of a question, drawn as people will see them. */
export function Options({ item, isSelected, isQuiz, onChange }: TProps) {
  const { t } = useTranslation();
  const { type, options = [] } = item;
  const right = Array.isArray(item.right) ? item.right : [];
  const canBeRight = isQuiz && type !== "ranking";
  const toggle = (id: string) => {
    const rest = right.filter((one) => one !== id);
    const next = right.includes(id) ? rest : type === "choices" ? [...rest, id] : [id];
    onChange({ right: next.length ? next : null });
  };
  const mark = (at: number) =>
    type === "choice" || type === "choices" ? (
      <span
        aria-hidden
        className={cn("size-5 shrink-0 border-2 border-strong", type === "choice" ? "rounded-full" : "rounded-md")}
      />
    ) : (
      <span aria-hidden className="w-5 shrink-0 text-center text-body-sm-medium text-tertiary tabular-nums">
        {at + 1}
      </span>
    );
  return (
    <div className="flex flex-col gap-1">
      <OptionList
        value={options}
        most={type === "ranking" ? 20 : 200}
        isSelected={isSelected}
        mark={mark}
        nameOf={(at) => t("pz-questionnaires:edit.option", { number: at + 1 })}
        add={t("pz-questionnaires:edit.add_option")}
        onChange={(next, step) => {
          const known = right.filter((id) => next.some((option) => option.id === id));
          onChange(
            { options: next, ...(known.length !== right.length && { right: known.length ? known : null }) },
            step
          );
        }}
        after={
          canBeRight
            ? ({ id, label }) => (
                <IconButton
                  variant={right.includes(id) ? "primary" : "ghost"}
                  size="sm"
                  aria-pressed={right.includes(id)}
                  aria-label={t("pz-questionnaires:edit.right_option", { name: label })}
                  title={t("pz-questionnaires:edit.right")}
                  icon={<Icon icon={TickOutline} tint={right.includes(id) ? undefined : "placeholder"} />}
                  onClick={() => toggle(id)}
                />
              )
            : undefined
        }
        more={
          type !== "ranking" &&
          !item.other && <Add label={t("pz-questionnaires:edit.add_other")} onClick={() => onChange({ other: true })} />
        }
      />
      {item.other && (
        <div className="flex min-h-11 items-center gap-3 rounded-lg border-2 border-dashed border-subtle px-3 text-body-md-regular text-tertiary">
          {mark(options.length)}
          <span className="flex-1">{t("pz-questionnaires:answer.other")}</span>
          {isSelected && (
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={t("pz-questionnaires:edit.remove", { name: t("pz-questionnaires:answer.other") })}
              icon={<Icon icon={CloseOutline} tint="tertiary" />}
              onClick={() => onChange({ other: false })}
            />
          )}
        </div>
      )}
    </div>
  );
}

/** Rows and columns beside each other, as they are written. */
export function TableLists({ item, isSelected, onChange }: Omit<TProps, "isQuiz">) {
  const { t } = useTranslation();
  const sides = [
    { key: "rows", most: 50 },
    { key: "columns", most: 20 },
  ] as const;
  return (
    <div className="grid gap-6 @xl:grid-cols-2">
      {sides.map(({ key, most }) => (
        <fieldset key={key} className="min-w-0">
          <legend className="pb-2 text-body-sm-medium text-secondary">{t(`pz-questionnaires:edit.${key}`)}</legend>
          <OptionList
            value={item[key] ?? []}
            most={most}
            isSelected={isSelected}
            nameOf={(at) => t(`pz-questionnaires:edit.${key}_number`, { number: at + 1 })}
            add={t(`pz-questionnaires:edit.add_${key}`)}
            onChange={(next, step) => onChange({ [key]: next }, step)}
          />
        </fieldset>
      ))}
    </div>
  );
}
