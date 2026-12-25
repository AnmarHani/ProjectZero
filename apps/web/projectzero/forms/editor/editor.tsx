// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Drawer, DrawerBody, DrawerPanel } from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { AddOutline, CloseOutline } from "@makeplane/propel/icons";
import { LanguageScope, useTranslation } from "@plane/i18n";
import { changeType, copyItem, insertAfter, MOST_ITEMS, moveItem, newItem, removeItem } from "../edit";
import type { TMemory } from "../edit";
import { Frame } from "../sheet";
import type { TDefinition, TItem, TItemType, TLook } from "../types";
import type { TDraft } from "../use-draft";
import { focusSoon, GrowingText } from "./growing-text";
import { ItemCard } from "./item-card";
import type { TItemActions } from "./item-card";
import { Outline } from "./outline";
import type { TShownProblems } from "./problems";
import { FormSettings, ItemSettings } from "./settings-panel";
import { TypeGrid, TypePicker } from "./type-picker";

type Props = { formId: string; draft: TDraft; look: TLook; problems: TShownProblems };

const scrollTo = (id: string) =>
  requestAnimationFrame(() => document.querySelector(`[data-item="${id}"]`)?.scrollIntoView({ block: "nearest" }));

/** The questions at one side, the form as people will see it in the middle, and what can be set at the other side. */
export function Editor({ formId, draft: { value: draft, change, undo, redo }, look, problems }: Props) {
  const { t, currentLocale } = useTranslation();
  const [selected, setSelected] = useState<string | null>(null);
  const [hasDrawer, setHasDrawer] = useState(false);
  const [last, setLast] = useState<TItemType>("choice");
  // What a question was before it got another type, for as long as the page is open.
  const memory = useRef<Record<string, TMemory>>({});
  const { items, language } = draft;
  const item = items.find(({ id }) => id === selected);

  const write = (make: (items: TItem[]) => TItem[], step?: string) =>
    change((before) => {
      const next = make(before.items);
      return next === before.items ? before : { ...before, items: next };
    }, step);

  const actions = useMemo<TItemActions>(
    () => ({
      select: setSelected,
      openSettings: () => setHasDrawer(true),
      change: (id, next, step) => write((all) => all.map((one) => (one.id === id ? { ...one, ...next } : one)), step),
      retype: (id, type) =>
        write((all) =>
          all.map((one) => {
            if (one.id !== id) return one;
            memory.current[id] = { ...memory.current[id], [one.type]: one };
            return changeType(one, type, memory.current[id]);
          })
        ),
      copy: (id) => {
        const source = latest.current.find((one) => one.id === id);
        if (!source || latest.current.length >= MOST_ITEMS) return;
        const copy = copyItem(source);
        write((all) => insertAfter(all, id, copy));
        setSelected(copy.id);
        focusSoon(`[data-item="${copy.id}"] [data-title]`);
      },
      remove: (id) => {
        const at = latest.current.findIndex((one) => one.id === id);
        const next = latest.current[at + 1] ?? latest.current[at - 1];
        write((all) => removeItem(all, id));
        setSelected(next?.id ?? null);
        if (next) focusSoon(`[data-item="${next.id}"] [data-title]`);
      },
      move: (id, by) => {
        write((all) => {
          const at = all.findIndex((one) => one.id === id);
          return moveItem(all, at, at + by);
        });
        scrollTo(id);
      },
      add: (after, type) => {
        if (latest.current.length >= MOST_ITEMS) return;
        const fresh = newItem(type);
        write((all) => insertAfter(all, after, fresh));
        setLast(type);
        setSelected(fresh.id);
        focusSoon(`[data-item="${fresh.id}"] [data-title]`);
      },
    }),
    // oxlint-disable-next-line react/exhaustive-deps -- `write` only passes on to `change`
    [change]
  );
  const box = useRef<HTMLDivElement>(null);
  const latest = useRef(items);
  latest.current = items;

  const keys = (event: KeyboardEvent) => {
    const isCtrl = event.ctrlKey || event.metaKey;
    const key = event.key.toLowerCase();
    if (isCtrl && key === "z") (event.shiftKey ? redo : undo)?.();
    else if (isCtrl && key === "y") redo?.();
    else if (isCtrl && key === "enter") actions.add(selected, last === "section" ? "choice" : last);
    else if (isCtrl && key === "d" && selected) actions.copy(selected);
    else if (event.altKey && selected && (key === "arrowup" || key === "arrowdown"))
      actions.move(selected, key === "arrowup" ? -1 : 1);
    else return;
    event.preventDefault();
    // Undo may take away the question one is in. The next key must still arrive here.
    requestAnimationFrame(() => document.activeElement === document.body && box.current?.focus());
  };

  const changeForm = (next: Partial<TDefinition>, step?: string) => change((before) => ({ ...before, ...next }), step);
  const settings = item ? (
    <ItemSettings
      draft={draft}
      item={item}
      onChange={(next, step) => actions.change(item.id, next, step && `${item.id}.${step}`)}
    />
  ) : (
    <FormSettings draft={draft} onChange={changeForm} endProblem={problems.form.end_url} />
  );

  return (
    // oxlint-disable-next-line jsx-a11y/no-static-element-interactions -- keys that work in all of its fields
    <div ref={box} tabIndex={-1} className="@container/editor flex size-full min-h-0 outline-none" onKeyDown={keys}>
      <aside className="hidden w-56 shrink-0 border-e border-subtle bg-surface-1 @min-[62rem]/editor:block @6xl/editor:w-64">
        <Outline
          items={items}
          selected={selected}
          wrong={problems.ids}
          onSelect={(id) => {
            setSelected(id);
            if (id) scrollTo(id);
          }}
          onMove={(from, to) => write((all) => moveItem(all, from, to))}
          onAdd={(type) => actions.add(selected, type)}
        />
      </aside>
      <div className="min-w-0 flex-1">
        <LanguageScope language={language}>
          <Frame
            look={look}
            form={draft}
            heading={
              <Heading
                draft={draft}
                problem={problems.form.no_title}
                onChange={changeForm}
                onSelect={() => setSelected(null)}
                onNext={() =>
                  items[0]
                    ? focusSoon(`[data-item="${items[0].id}"] [data-title]`)
                    : focusSoon("[data-first-types] button")
                }
              />
            }
          >
            <div className="mx-auto flex w-full max-w-2xl flex-col gap-6 px-6 pt-8 pb-24 @2xl:px-10 @2xl:pt-12">
              {items.map((one, at) => (
                <ItemCard
                  key={one.id}
                  formId={formId}
                  item={one}
                  isFirst={at === 0}
                  isLast={at === items.length - 1}
                  isSelected={one.id === selected}
                  isQuiz={!!draft.quiz}
                  problems={problems.items[one.id] ?? []}
                  language={currentLocale}
                  actions={actions}
                />
              ))}
              <LanguageScope language={currentLocale}>
                <AddLast
                  isEmpty={!items.length}
                  problem={problems.form.no_questions}
                  onPick={(type) => actions.add(null, type)}
                />
              </LanguageScope>
            </div>
          </Frame>
        </LanguageScope>
      </div>
      <aside
        aria-label={t("pz-questionnaires:edit.settings")}
        className="vertical-scrollbar hidden w-80 shrink-0 overflow-y-auto border-s border-subtle bg-surface-1 pb-24 @3xl/editor:block @6xl/editor:w-88"
      >
        {settings}
      </aside>
      <Drawer
        open={hasDrawer}
        swipeDirection={document.dir === "rtl" ? "left" : "right"}
        onOpenChange={(open) => setHasDrawer(open)}
      >
        <DrawerPanel variant="overlay" side="end" size="sm" aria-label={t("pz-questionnaires:edit.settings")}>
          <div className="absolute end-3 top-3 z-10">
            <IconButton
              variant="ghost"
              size="md"
              aria-label={t("pz-questionnaires:close")}
              icon={<Icon icon={CloseOutline} />}
              onClick={() => setHasDrawer(false)}
            />
          </div>
          <DrawerBody>{settings}</DrawerBody>
        </DrawerPanel>
      </Drawer>
    </div>
  );
}

type THeading = {
  draft: TDefinition;
  problem?: string;
  onChange: (change: Partial<TDefinition>, step?: string) => void;
  onSelect: () => void;
  onNext: () => void;
};

/** The title and the description, written in the band itself. */
function Heading({ draft, problem, onChange, onSelect, onNext }: THeading) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-2 @4xl:my-auto" onFocus={onSelect}>
      <GrowingText
        data-form-title
        aria-label={t("pz-questionnaires:edit.form_title")}
        placeholder={t("pz-questionnaires:edit.form_title")}
        className="text-h2-semibold @4xl:text-(length:--text-40) @4xl:leading-tight"
        maxLength={300}
        value={draft.title}
        onChange={(title) => onChange({ title }, "title")}
        onEnter={onNext}
        // oxlint-disable-next-line jsx-a11y/no-autofocus -- a new form begins with its name
        autoFocus={!draft.title}
      />
      <GrowingText
        aria-label={t("pz-questionnaires:edit.form_text")}
        placeholder={t("pz-questionnaires:edit.form_text")}
        className="text-body-md-regular opacity-90"
        maxLength={5000}
        value={draft.description}
        onChange={(description) => onChange({ description }, "description")}
      />
      {problem && (
        <p role="alert" className="w-fit rounded-md bg-surface-1 px-2 py-1 text-body-sm-medium text-danger-primary">
          {problem}
        </p>
      )}
    </div>
  );
}

type TAddLast = { isEmpty: boolean; problem?: string; onPick: (type: TItemType) => void };

/** At the end of the form. As long as there is no question, every type lies open here. */
function AddLast({ isEmpty, problem, onPick }: TAddLast) {
  const { t, currentLocale } = useTranslation();
  if (!isEmpty)
    return (
      <div className="flex justify-center pt-4">
        <TypePicker
          onPick={onPick}
          trigger={
            <Button
              variant="secondary"
              size="lg"
              stretch="auto"
              icon={<Icon icon={AddOutline} />}
              label={t("pz-questionnaires:edit.add")}
            />
          }
        />
      </div>
    );
  return (
    <div data-first-types dir={currentLocale === "ar" ? "rtl" : "ltr"} className="flex flex-col gap-4">
      <h2 className="text-h5-semibold">{t("pz-questionnaires:edit.first")}</h2>
      {problem && (
        <p role="alert" className="text-body-sm-medium text-danger-primary">
          {problem}
        </p>
      )}
      <TypeGrid onPick={onPick} />
    </div>
  );
}
