// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useTheme } from "next-themes";
import { ArrowLeftOutline, LockOutline, UserOutline } from "@makeplane/propel/icons";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { Icon } from "@makeplane/propel/components/icon";
import { BrandLogo } from "@plane/blocks/icons";
import { getDirection, useTranslation } from "@plane/i18n";
import { cn, useBrand } from "@plane/utils";
import { DEFAULT_COLOUR, readableInk, WHITE } from "@/projectzero/brand/ink";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "@/projectzero/styles/charts.css";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "@/projectzero/styles/forms.css";
import { AnswerField } from "./answer-field";
import type { TRemote } from "./answer-field-remote";
import { toSend, wrongIn, wrongWith } from "./check";
import { isGiven, shownItems } from "./rules";
import { Shape } from "./shapes";
import type { TAsked, TItem, TLook, TPublicForm, TValue, TValues } from "./types";
import { useWrongText } from "./wrong-text";

/** After this many the shapes are too small to touch, and a line says as much. */
const MOST_IN_STRIP = 14;

type TFrame = {
  look: TLook;
  form: Pick<TPublicForm, "title" | "description" | "language">;
  /** In the place of the title and the description, while they are written. */
  heading?: ReactNode;
  /** In the band: how far one is. */
  aside?: ReactNode;
  /** Above the questions while one scrolls on a phone. */
  strip?: ReactNode;
  /** On a phone the band is only at the beginning. */
  isBandShort?: boolean;
  children: ReactNode;
};

/**
 * The page of a form: a band in its colour with its name, and the questions beside it, or below it where there is no
 * room. It fills the box that it stands in, so the preview in the editor is the page itself.
 */
export function Frame({ look, form, heading, aside, strip, isBandShort = false, children }: TFrame) {
  const brand = useBrand();
  const { resolvedTheme } = useTheme();
  const colour = look.color ?? brand.primary_color ?? DEFAULT_COLOUR;
  const ink = readableInk(colour);
  const tokens = look.tokens?.[resolvedTheme?.includes("dark") ? "dark" : "light"];
  const band = { backgroundColor: colour, color: ink };
  return (
    <div
      lang={form.language}
      dir={getDirection(form.language)}
      style={tokens}
      className="@container size-full bg-surface-1 text-primary"
    >
      <div className="vertical-scrollbar h-full overflow-y-auto @4xl:flex @4xl:overflow-hidden">
        <header
          style={band}
          className={cn(
            "flex flex-col gap-6 px-5 pt-5 pb-7 @4xl:h-full @4xl:w-2/5 @4xl:max-w-xl @4xl:shrink-0 @4xl:gap-10 @4xl:overflow-y-auto @4xl:p-10",
            isBandShort && "hidden @4xl:flex"
          )}
        >
          <BrandLogo ground={ink === WHITE ? "dark" : "light"} onColour={colour} height={26} />
          {heading ?? (
            <div className="flex flex-col gap-3 @4xl:my-auto">
              {form.title && (
                <h1 className="text-h2-semibold text-balance [overflow-wrap:anywhere] @4xl:text-(length:--text-40) @4xl:leading-tight">
                  {form.title}
                </h1>
              )}
              {form.description && (
                <p className="max-w-prose text-body-md-regular [overflow-wrap:anywhere] whitespace-pre-line opacity-90">
                  {form.description}
                </p>
              )}
            </div>
          )}
          {aside && <div className="hidden @4xl:block">{aside}</div>}
        </header>
        {strip && (
          <div style={band} className="sticky top-0 z-10 px-5 py-2.5 @4xl:hidden">
            {strip}
          </div>
        )}
        <main className="@container @4xl:h-full @4xl:min-w-0 @4xl:flex-1 @4xl:overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}

/** One shape for each question, in the ink of the band. It fills when the question is answered. */
export function Shapes({
  items,
  values,
  isDone = false,
  isStrip = false,
  onPick,
}: {
  items: TItem[];
  values: TValues;
  isDone?: boolean;
  isStrip?: boolean;
  onPick?: (id: string) => void;
}) {
  const { t } = useTranslation();
  const questions = items.filter(({ type }) => type !== "section");
  const isAnswered = ({ id }: TItem) => isDone || isGiven(values[id]);
  const count = questions.filter(isAnswered).length;
  const said = t("pz-questionnaires:page.progress", { count, all: questions.length });
  const size = isStrip ? "size-4.5" : questions.length > 40 ? "size-5" : questions.length > 16 ? "size-7" : "size-10";
  return (
    <div
      role="progressbar"
      aria-label={t("pz-questionnaires:page.progress_label")}
      aria-valuemin={0}
      aria-valuemax={questions.length}
      aria-valuenow={count}
      aria-valuetext={said}
      className="flex flex-col gap-3"
    >
      {isStrip && questions.length > MOST_IN_STRIP ? (
        <span className="my-1.5 block h-1.5 overflow-hidden rounded-full bg-current/25">
          <span
            className="block h-full rounded-full bg-current transition-[width] motion-reduce:transition-none"
            style={{ width: `${(count / questions.length) * 100}%` }}
          />
        </span>
      ) : (
        <span className={cn("flex flex-wrap", isStrip ? "gap-1.5" : "gap-3")}>
          {questions.map((item, at) => (
            // The questions themselves are reached with every key. This is a shorter way for the mouse.
            // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions
            <span
              key={`${item.id}${isAnswered(item)}`}
              title={isStrip ? undefined : item.title}
              style={{ "--at": at } as React.CSSProperties}
              className={cn(
                onPick && !isDone && "cursor-pointer",
                isDone ? "pz-form-hop" : isAnswered(item) ? "pz-form-pop" : "opacity-55"
              )}
              onClick={() => !isDone && onPick?.(item.id)}
            >
              <Shape type={item.type} isOpen={!isAnswered(item)} className={size} />
            </span>
          ))}
        </span>
      )}
      {!isStrip && !isDone && <span className="text-body-sm-regular opacity-90">{said}</span>}
    </div>
  );
}

/** What is kept of the person, in the words of what the server does. */
function Kept({ asked }: { asked: TAsked }) {
  const { t } = useTranslation();
  const isNamed = asked.keeps === "name";
  return (
    <p className="flex items-start gap-2 text-body-sm-regular text-secondary">
      <span className="mt-0.5 shrink-0">
        <Icon icon={isNamed ? UserOutline : LockOutline} tint="tertiary" />
      </span>
      <span>{t(`pz-questionnaires:page.keeps.${asked.keeps}`, { name: asked.name ?? "" })}</span>
    </p>
  );
}

type TProblem = { wrong?: Record<string, string>; message?: string };
export type TSheetProps = {
  asked: TAsked & TLook;
  pictureUrl: (picture: string) => string;
  remote: TRemote;
  start?: TValues;
  /** Said above the first question. */
  note?: ReactNode;
  onChange?: (values: TValues) => void;
  /** Gives what was refused, or nothing once it is saved. */
  onSend: (values: TValues, more: { copy: boolean; fax: string }) => Promise<TProblem | undefined>;
  /** An answer that was sent before is changed. */
  isChange?: boolean;
};

export function FormSheet({ asked, pictureUrl, remote, start, note, onChange, onSend, isChange = false }: TSheetProps) {
  const { t } = useTranslation();
  const { form } = asked;
  const isOneByOne = form.paging === "one";
  const [values, setValues] = useState<TValues>(start ?? {});
  const [wrong, setWrong] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string>();
  const [isBusy, setIsBusy] = useState(false);
  const [copy, setCopy] = useState(false);
  const [fax, setFax] = useState("");
  const [uploads, setUploads] = useState(0);
  // Who comes back goes on where something is missing.
  const [begin] = useState(() =>
    isOneByOne && !isChange && start && Object.keys(start).length
      ? shownItems(form.items, start).find(({ id, type }) => type !== "section" && !isGiven(start[id]))?.id
      : undefined
  );
  const [at, setAt] = useState(begin);
  const [direction, setDirection] = useState(1);
  const box = useRef<HTMLFormElement>(null);
  const waiting = useRef<number>(undefined);

  const items = useMemo(() => shownItems(form.items, values), [form.items, values]);
  // A question that an earlier answer has hidden cannot be where one is.
  const step = Math.max(
    0,
    items.findIndex(({ id }) => id === at)
  );
  const isLast = !isOneByOne || step >= items.length - 1;
  // An answer that is sent too early would leave the file out without a word.
  const isUploading = uploads > 0 && (isLast || items[step]?.type === "file");
  const { upload } = remote;
  const watched = useMemo<TRemote>(
    () => ({
      ...remote,
      upload:
        upload &&
        (async (question, file) => {
          setUploads((before) => before + 1);
          try {
            return await upload(question, file);
          } finally {
            setUploads((before) => before - 1);
          }
        }),
    }),
    [remote, upload]
  );
  useEffect(() => () => window.clearTimeout(waiting.current), []);

  const answer = useCallback((item: TItem, value: TValue | undefined) => {
    setValues((before) => ({ ...before, [item.id]: value }));
    setMessage(undefined);
    setWrong((before) => {
      if (!(item.id in before)) return before;
      const { [item.id]: _, ...rest } = before;
      const code = wrongWith(item, value);
      return code ? { ...rest, [item.id]: code } : rest;
    });
  }, []);
  useEffect(() => onChange?.(values), [values, onChange]);

  const focus = (id: string) =>
    requestAnimationFrame(() => {
      const question = box.current?.querySelector<HTMLElement>(`[data-question="${id}"]`);
      if (!question) return;
      const isStill = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      question.scrollIntoView({ block: "center", behavior: isStill ? "auto" : "smooth" });
      // On a phone the keyboard would jump up at each step.
      const field = question.querySelector<HTMLElement>("input:not([hidden]), textarea, select, button");
      const target = window.matchMedia("(pointer: fine)").matches || id in wrong ? field : null;
      (target ?? question).focus({ preventScroll: true });
    });
  const goTo = (id: string) => {
    window.clearTimeout(waiting.current);
    if (isOneByOne) {
      setDirection(items.findIndex((item) => item.id === id) < step ? -1 : 1);
      setAt(id);
    }
    focus(id);
  };

  const send = async () => {
    if (uploads > 0) return;
    const found = wrongIn(form.items, values);
    const [first] = Object.keys(found);
    if (first) {
      setWrong(found);
      return goTo(first);
    }
    const ready = toSend(form.items, values);
    if (!Object.keys(ready).length) return setMessage(t("pz-questionnaires:page.nothing"));
    setIsBusy(true);
    setMessage(undefined);
    const refused = await onSend(ready, { copy, fax });
    setIsBusy(false);
    if (!refused) return;
    setWrong(refused.wrong ?? {});
    setMessage(refused.message);
    const [other] = Object.keys(refused.wrong ?? {});
    if (other) goTo(other);
  };

  /** One step on, if this one is in order. */
  const next = () => {
    window.clearTimeout(waiting.current);
    const item = items[step];
    if (isUploading) return;
    const code = item && item.type !== "section" ? wrongWith(item, values[item.id]) : null;
    if (code) {
      setWrong((before) => ({ ...before, [item.id]: code }));
      return focus(item.id);
    }
    if (isLast) return void send();
    goTo(items[step + 1].id);
  };
  const latest = useRef(next);
  latest.current = next;

  const after = (item: TItem) => (isChoice?: boolean) => {
    if (isOneByOne) {
      window.clearTimeout(waiting.current);
      // Long enough to see what one chose. The last one is never sent by a slip of the finger.
      if (isChoice && !isLast) waiting.current = window.setTimeout(() => latest.current(), 380);
      else if (!isChoice) next();
      return;
    }
    if (isChoice) return;
    const following = items.slice(items.indexOf(item) + 1).find(({ type }) => type !== "section");
    if (following) focus(following.id);
    else box.current?.querySelector<HTMLElement>("button[type=submit]")?.focus();
  };

  const shown = isOneByOne ? items.slice(step, step + 1) : items;
  const count = Object.keys(wrong).filter((id) => items.some((item) => item.id === id)).length;

  return (
    <Frame
      look={asked}
      form={form}
      aside={<Shapes items={items} values={values} onPick={goTo} />}
      strip={<Shapes items={items} values={values} isStrip onPick={goTo} />}
      isBandShort={isOneByOne && step > 0}
    >
      <form
        ref={box}
        noValidate
        className={cn(
          "mx-auto flex w-full max-w-2xl flex-col gap-10 px-5 py-8 @2xl:px-10 @2xl:py-14",
          isOneByOne && "min-h-full"
        )}
        onSubmit={(event) => {
          event.preventDefault();
          if (isOneByOne) next();
          else void send();
        }}
      >
        {(step === 0 || at === begin) && note}
        <div className={cn("flex flex-col gap-12", isOneByOne && "my-auto")}>
          {shown.map((item) => (
            <div
              key={item.id}
              data-question={item.id}
              tabIndex={-1}
              className={cn("outline-none", isOneByOne && "pz-form-in")}
              style={{ "--pz-form-from": `calc(${direction} * 1.5rem)` } as React.CSSProperties}
            >
              {item.type === "section" ? (
                <Section item={item} pictureUrl={pictureUrl} />
              ) : (
                <Question
                  item={item}
                  value={values[item.id]}
                  wrong={wrong[item.id]}
                  onChange={(value) => answer(item, value)}
                  onNext={after(item)}
                  remote={watched}
                />
              )}
            </div>
          ))}
        </div>

        {/* For programs that fill in whatever they find. */}
        <div aria-hidden className="absolute -start-[200vw] h-0 overflow-hidden">
          <label>
            Fax
            <input
              tabIndex={-1}
              autoComplete="off"
              name="fax"
              value={fax}
              onChange={({ target }) => setFax(target.value)}
            />
          </label>
        </div>

        <div className="flex flex-col gap-5">
          {isLast && (
            <>
              {asked.copy_to && (
                <CheckboxField
                  size="md"
                  checked={copy}
                  onCheckedChange={(isOn) => setCopy(isOn === true)}
                  label={t("pz-questionnaires:page.copy", { address: asked.copy_to })}
                />
              )}
              <Kept asked={asked} />
            </>
          )}
          {isUploading && (
            <p role="status" className="text-body-md-regular text-secondary">
              {t("pz-questionnaires:page.uploading")}
            </p>
          )}
          {(message || (!isOneByOne && count > 0)) && (
            <p role="alert" className="text-body-md-medium text-danger-primary">
              {message ?? t("pz-questionnaires:page.wrong", { count })}
            </p>
          )}
          <div className="flex items-center gap-3 [&_button]:h-12 [&_button]:px-5 [&_button]:text-body-md-medium">
            {isOneByOne && step > 0 && (
              <Button
                variant="secondary"
                size="lg"
                stretch="auto"
                icon={
                  <span className="pz-mirror-inline">
                    <Icon icon={ArrowLeftOutline} />
                  </span>
                }
                label={t("pz-questionnaires:page.back")}
                onClick={() => goTo(items[step - 1].id)}
              />
            )}
            <div className="min-w-0 flex-1 @md:min-w-44 @md:flex-none">
              <Button
                type="submit"
                variant="primary"
                size="lg"
                stretch="full"
                loading={isBusy || isUploading}
                label={t(
                  !isLast
                    ? "pz-questionnaires:page.next"
                    : isChange
                      ? "pz-questionnaires:page.save"
                      : "pz-questionnaires:page.send"
                )}
              />
            </div>
          </div>
        </div>
      </form>
    </Frame>
  );
}

export function Section({ item, pictureUrl }: { item: TItem; pictureUrl: (picture: string) => string }) {
  return (
    <div className="flex flex-col gap-3 border-t-4 border-accent-strong pt-5">
      {item.title && <h2 className="text-h3-semibold [overflow-wrap:anywhere]">{item.title}</h2>}
      {item.help && (
        <p className="text-body-md-regular [overflow-wrap:anywhere] whitespace-pre-line text-secondary">{item.help}</p>
      )}
      {item.picture && (
        <img src={pictureUrl(item.picture)} alt="" className="max-h-96 w-full rounded-lg object-contain" />
      )}
    </div>
  );
}

type TQuestionProps = {
  item: TItem;
  value: TValue | undefined;
  wrong?: string;
  onChange: (value: TValue | undefined) => void;
  onNext: (isChoice?: boolean) => void;
  remote: TRemote;
};

function Question({ item, value, wrong, onChange, onNext, remote }: TQuestionProps) {
  const id = useId();
  const wrongText = useWrongText();
  const described = [item.help && `${id}-help`, wrong && `${id}-wrong`].filter(Boolean).join(" ");
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id={id} className="text-h4-semibold [overflow-wrap:anywhere]">
          {item.title}
          {item.required && (
            <span aria-hidden className="ms-1 text-danger-primary">
              *
            </span>
          )}
        </h2>
        {item.help && (
          <p
            id={`${id}-help`}
            className="text-body-md-regular [overflow-wrap:anywhere] whitespace-pre-line text-secondary"
          >
            {item.help}
          </p>
        )}
      </div>
      <AnswerField
        item={item}
        value={value}
        onChange={onChange}
        onNext={onNext}
        labelledBy={id}
        describedBy={described || undefined}
        isWrong={!!wrong}
        remote={remote}
      />
      {wrong && (
        <p id={`${id}-wrong`} role="alert" className="text-body-sm-medium text-danger-primary">
          {wrongText(item, wrong)}
        </p>
      )}
    </div>
  );
}
