// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { KeyboardEvent, MouseEvent, ReactNode } from "react";
import { CloseOutline, StarFilled, StarOutline, TickOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { FileField, PersonField } from "./answer-field-remote";
import type { TRemote } from "./answer-field-remote";
import type { TChosen, TItem, TOption, TValue } from "./types";

export type TFieldProps = {
  item: TItem;
  value: TValue | undefined;
  onChange: (value: TValue | undefined) => void;
  /** Enter, or the one choice that was to make. */
  onNext?: (isChoice?: boolean) => void;
  /** The ids of the title, the help and what is wrong. */
  labelledBy: string;
  describedBy?: string;
  isWrong?: boolean;
  remote: TRemote;
};

/** Every place to touch is at least 48 px high. */
const BOX =
  "min-h-12 rounded-lg border-2 bg-surface-1 text-body-md-regular text-primary transition-colors motion-reduce:transition-none";
const LINE = `${BOX} w-full px-4 py-2.5 outline-none placeholder:text-placeholder focus:border-accent-strong`;
const TOUCH = `${BOX} flex cursor-pointer items-center gap-3 px-4 py-2.5 has-focus-visible:ring-2 has-focus-visible:ring-accent-strong has-focus-visible:ring-offset-2`;
const state = (isOn: boolean) =>
  isOn ? "border-accent-strong bg-accent-subtle font-medium" : "border-subtle hover:border-strong";

/** The native button stays for keys and screen readers, and what is drawn follows it. */
const Hidden = ({ type, ...props }: { type: "radio" | "checkbox" } & React.ComponentProps<"input">) => (
  <input type={type} className="sr-only" {...props} />
);

const Mark = ({ isRound, isOn }: { isRound: boolean; isOn: boolean }) => (
  <span
    aria-hidden
    className={cn(
      "grid size-6 shrink-0 place-items-center border-2 transition-colors motion-reduce:transition-none",
      isRound ? "rounded-full" : "rounded-md",
      isOn ? "border-accent-strong bg-accent-primary text-on-color" : "border-strong"
    )}
  >
    {isOn && <TickOutline className="size-4" />}
  </span>
);

const idOf = (one: TChosen) => (typeof one === "string" ? one : "other");
const chosenOf = (value: TValue | undefined): TChosen[] =>
  value === undefined ? [] : Array.isArray(value) ? value : [value as TChosen];

function TextField({ item, value, onChange, onNext, labelledBy, describedBy, isWrong }: TFieldProps) {
  const { t, currentLocale } = useTranslation();
  const common = {
    "aria-labelledby": labelledBy,
    "aria-describedby": describedBy,
    "aria-invalid": isWrong,
    "aria-required": item.required,
  };
  const border = isWrong ? "border-danger-strong" : "border-subtle hover:border-strong";
  if (item.type === "long_text")
    return (
      <textarea
        {...common}
        rows={4}
        className={cn(LINE, border, "field-sizing-content max-h-96 min-h-28 resize-y")}
        placeholder={t("pz-questionnaires:answer.type_here")}
        value={(value as string | undefined) ?? ""}
        onChange={(event) => onChange(event.target.value)}
      />
    );
  const kind = {
    email: { type: "email", autoComplete: "email", placeholder: "name@example.com", dir: "ltr" },
    phone: { type: "tel", autoComplete: "tel", placeholder: "+000 000 0000", dir: "ltr" },
    link: { type: "url", autoComplete: "url", placeholder: "https://", dir: "ltr" },
    date: { type: "date" },
    time: { type: "time" },
  }[item.type as string] ?? { type: "text", placeholder: t("pz-questionnaires:answer.type_here") };
  const isMoment = item.type === "date" || item.type === "time";
  return (
    <input
      {...common}
      {...kind}
      lang={currentLocale}
      className={cn(LINE, border, isMoment && "max-w-64")}
      min={(item.type === "date" && item.low) || undefined}
      max={(item.type === "date" && item.high) || undefined}
      value={(value as string | undefined) ?? ""}
      onChange={(event) => onChange(event.target.value || undefined)}
      onKeyDown={(event) => goOn(event, onNext)}
    />
  );
}

function goOn(event: KeyboardEvent, onNext?: () => void) {
  if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
  event.preventDefault();
  onNext?.();
}

/** A touch settles the one choice there was to make. An arrow key only passes by, and comes from the button itself. */
const settled = (onNext: TFieldProps["onNext"]) => (event: MouseEvent) => {
  if (!(event.target instanceof HTMLInputElement)) onNext?.(true);
};

/** Kept as it is typed, because "2." is on its way to 2.5. */
function NumberField({ item, value, onChange, onNext, labelledBy, describedBy, isWrong }: TFieldProps) {
  const [text, setText] = useState(() => (value === undefined ? "" : String(value)));
  const read = (typed: string) => {
    setText(typed);
    const plain = typed
      .trim()
      .replace(/[٠-٩]/g, (digit) => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)))
      .replace(/[,٫]/, ".");
    onChange(plain ? (/^[+-]?\d*\.?\d+$|^[+-]?\d+\.$/.test(plain) ? Number(plain) : Number.NaN) : undefined);
  };
  return (
    <input
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      aria-invalid={isWrong}
      aria-required={item.required}
      type="text"
      dir="ltr"
      inputMode={item.whole && Number(item.low ?? -1) >= 0 ? "numeric" : "decimal"}
      className={cn(
        LINE,
        "max-w-64 text-start",
        isWrong ? "border-danger-strong" : "border-subtle hover:border-strong"
      )}
      placeholder="0"
      value={text}
      onChange={(event) => read(event.target.value)}
      onKeyDown={(event) => goOn(event, onNext)}
    />
  );
}

function ChoiceField({ item, value, onChange, onNext, labelledBy, describedBy }: TFieldProps) {
  const { t } = useTranslation();
  const isMany = item.type === "choices";
  const chosen = chosenOf(value);
  const other = chosen.find((one) => typeof one === "object");
  const short = (item.options ?? []).every(({ label }) => label.length <= 18);

  const choose = (one: TChosen, isPicked: boolean) => {
    if (!isMany) return onChange(one);
    const rest = chosen.filter((each) => idOf(each) !== idOf(one));
    const next = isPicked ? [...rest, one] : rest;
    onChange(next.length ? next : undefined);
  };
  const row = (id: string, label: ReactNode, one: TChosen) => {
    const isOn = chosen.some((each) => idOf(each) === id);
    return (
      // oxlint-disable-next-line jsx-a11y/label-has-associated-control -- the input stands inside
      <label
        key={id}
        className={cn(TOUCH, state(isOn))}
        onClick={isMany || id === "other" ? undefined : settled(onNext)}
      >
        <Hidden
          type={isMany ? "checkbox" : "radio"}
          name={item.id}
          checked={isOn}
          onChange={(event) => choose(one, event.target.checked)}
          onKeyDown={(event) => goOn(event, onNext)}
        />
        <Mark isRound={!isMany} isOn={isOn} />
        <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{label}</span>
      </label>
    );
  };
  return (
    <div
      role={isMany ? "group" : "radiogroup"}
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      className={cn("grid gap-2", short && (item.options?.length ?? 0) > 3 && "@xl:grid-cols-2")}
    >
      {(item.options ?? []).map(({ id, label }) => row(id, label, id))}
      {item.other && row("other", t("pz-questionnaires:answer.other"), { other: "" })}
      {other && (
        <OtherText
          isWide={short}
          value={other.other}
          onChange={(text) => choose({ other: text }, true)}
          onNext={onNext}
        />
      )}
    </div>
  );
}

const OtherText = ({
  value,
  onChange,
  onNext,
  isWide = false,
}: {
  value: string;
  onChange: (text: string) => void;
  onNext?: () => void;
  isWide?: boolean;
}) => {
  const { t } = useTranslation();
  return (
    <input
      type="text"
      className={cn(LINE, "border-subtle", isWide && "@xl:col-span-full")}
      aria-label={t("pz-questionnaires:answer.other_text")}
      placeholder={t("pz-questionnaires:answer.other_text")}
      maxLength={500}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      onKeyDown={(event) => goOn(event, onNext)}
      // oxlint-disable-next-line jsx_a11y/no-autofocus -- it appears because the person asked for it
      autoFocus={!value}
    />
  );
};

/** The list of the device, which on a phone is the easiest one to use with one hand. */
function DropdownField({ item, value, onChange, onNext, labelledBy, describedBy, isWrong }: TFieldProps) {
  const { t } = useTranslation();
  const [chosen] = chosenOf(value);
  return (
    <div className="flex flex-col gap-2">
      <select
        aria-labelledby={labelledBy}
        aria-describedby={describedBy}
        aria-invalid={isWrong}
        aria-required={item.required}
        className={cn(
          LINE,
          "cursor-pointer",
          isWrong ? "border-danger-strong" : "border-subtle hover:border-strong",
          !chosen && "text-tertiary"
        )}
        value={chosen === undefined ? "" : idOf(chosen)}
        onChange={({ target }) =>
          onChange(target.value === "" ? undefined : target.value === "other" ? { other: "" } : target.value)
        }
      >
        <option value="">{t("pz-questionnaires:answer.choose")}</option>
        {(item.options ?? []).map(({ id, label }) => (
          <option key={id} value={id} className="text-primary">
            {label}
          </option>
        ))}
        {item.other && <option value="other">{t("pz-questionnaires:answer.other")}</option>}
      </select>
      {typeof chosen === "object" && (
        <OtherText value={chosen.other} onChange={(text) => onChange({ other: text })} onNext={onNext} />
      )}
    </div>
  );
}

function YesNoField({ item, value, onChange, onNext, labelledBy, describedBy }: TFieldProps) {
  const { t } = useTranslation();
  return (
    <div
      role="radiogroup"
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      className="grid max-w-md grid-cols-2 gap-3"
    >
      {[true, false].map((answer) => {
        const isOn = value === answer;
        const Icon = answer ? TickOutline : CloseOutline;
        return (
          <label
            key={String(answer)}
            className={cn(TOUCH, state(isOn), "min-h-24 flex-col justify-center gap-1 text-h6-medium")}
            onClick={settled(onNext)}
          >
            <Hidden
              type="radio"
              name={item.id}
              checked={isOn}
              onChange={() => onChange(answer)}
              onKeyDown={(event) => goOn(event, onNext)}
            />
            <Icon aria-hidden className={cn("size-7", isOn ? "text-accent-primary" : "text-tertiary")} />
            {t(answer ? "pz-questionnaires:answer.yes" : "pz-questionnaires:answer.no")}
          </label>
        );
      })}
    </div>
  );
}

function ScaleField({ item, value, onChange, onNext, labelledBy, describedBy }: TFieldProps) {
  const [low, high] = [Number(item.low ?? 1), Number(item.high ?? 5)];
  const steps = Array.from({ length: high - low + 1 }, (_, at) => low + at);
  const isLong = steps.length > 6;
  return (
    <div className="flex flex-col gap-2">
      <div
        role="radiogroup"
        aria-labelledby={labelledBy}
        aria-describedby={describedBy}
        className={cn("grid gap-1.5", isLong ? "grid-cols-6 @xl:grid-cols-(--steps)" : "grid-cols-(--steps)")}
        style={{ "--steps": `repeat(${steps.length}, minmax(0, 1fr))` } as React.CSSProperties}
      >
        {steps.map((step) => {
          const isOn = value === step;
          return (
            <label
              key={step}
              className={cn(
                TOUCH,
                "justify-center px-0 text-h6-medium tabular-nums",
                isOn ? "border-accent-strong bg-accent-primary text-on-color" : state(false)
              )}
              onClick={settled(onNext)}
            >
              <Hidden
                type="radio"
                name={item.id}
                checked={isOn}
                onChange={() => onChange(step)}
                onKeyDown={(event) => goOn(event, onNext)}
              />
              {step}
            </label>
          );
        })}
      </div>
      {(item.low_label || item.high_label) && (
        <div className="flex justify-between gap-6 text-body-xs-regular text-secondary">
          <span>{isLong && item.low_label ? `${low}: ${item.low_label}` : item.low_label}</span>
          <span className="text-end">
            {isLong && item.high_label ? `${high}: ${item.high_label}` : item.high_label}
          </span>
        </div>
      )}
    </div>
  );
}

function StarsField({ item, value, onChange, onNext, labelledBy, describedBy }: TFieldProps) {
  const { t } = useTranslation();
  const [aimed, setAimed] = useState<number | null>(null);
  const lit = aimed ?? (value as number | undefined) ?? 0;
  return (
    <div
      role="radiogroup"
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      className="flex flex-wrap gap-y-1"
      onPointerLeave={() => setAimed(null)}
    >
      {Array.from({ length: Number(item.high ?? 5) }, (_, at) => {
        const Star = at < lit ? StarFilled : StarOutline;
        return (
          // oxlint-disable-next-line jsx-a11y/label-has-associated-control -- the input stands inside
          <label
            key={at}
            className="grid size-12 cursor-pointer place-items-center rounded-lg transition-transform active:scale-90 has-focus-visible:ring-2 has-focus-visible:ring-accent-strong motion-reduce:transition-none"
            onPointerEnter={(event) => event.pointerType === "mouse" && setAimed(at + 1)}
            onClick={settled(onNext)}
          >
            <Hidden
              type="radio"
              name={item.id}
              checked={value === at + 1}
              aria-label={t("pz-questionnaires:answer.stars", { count: at + 1 })}
              onChange={() => onChange(at + 1)}
              onKeyDown={(event) => goOn(event, onNext)}
            />
            <Star aria-hidden className={cn("size-9", at < lit ? "text-(--chart-4)" : "text-placeholder")} />
          </label>
        );
      })}
    </div>
  );
}

/** Touched one after the other, the best first. That is easier on a phone than dragging, and works with every key. */
function RankingField({ item, value, onChange, labelledBy, describedBy }: TFieldProps) {
  const { t } = useTranslation();
  const order = (value as string[] | undefined) ?? [];
  const toggle = (id: string) => {
    const next = order.includes(id) ? order.filter((each) => each !== id) : [...order, id];
    onChange(next.length ? next : undefined);
  };
  return (
    <div role="group" aria-labelledby={labelledBy} aria-describedby={describedBy} className="flex flex-col gap-2">
      <p className="text-body-sm-regular text-secondary">{t("pz-questionnaires:answer.ranking")}</p>
      {(item.options ?? []).map(({ id, label }) => {
        const place = order.indexOf(id) + 1;
        return (
          <button
            key={id}
            type="button"
            aria-label={
              place
                ? t("pz-questionnaires:answer.ranked", { name: label, place })
                : t("pz-questionnaires:answer.not_ranked", { name: label })
            }
            className={cn(
              TOUCH,
              state(place > 0),
              "w-full text-start outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-offset-2"
            )}
            onClick={() => toggle(id)}
          >
            <span
              className={cn(
                "grid size-7 shrink-0 place-items-center rounded-full border-2 text-body-sm-semibold tabular-nums",
                place ? "border-accent-strong bg-accent-primary text-on-color" : "border-dashed border-strong"
              )}
            >
              {place || ""}
            </span>
            <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{label}</span>
          </button>
        );
      })}
    </div>
  );
}

/** Columns above one another on a phone, and a real table where there is room for one. */
function TableField({ item, value, onChange, labelledBy, describedBy }: TFieldProps) {
  const given = (value as Record<string, string | string[]> | undefined) ?? {};
  const columns = item.columns ?? [];
  const pick = (row: string, column: string, isPicked: boolean) => {
    const before = given[row];
    const rest = Array.isArray(before) ? before.filter((one) => one !== column) : [];
    const next = item.several ? (isPicked ? [...rest, column] : rest) : column;
    const { [row]: _, ...others } = given;
    const all = next.length ? { ...others, [row]: next } : others;
    onChange(Object.keys(all).length ? all : undefined);
  };
  const isOn = (row: string, column: string) => (item.several ? !!given[row]?.includes(column) : given[row] === column);
  const isWide = columns.length > 6 || columns.some(({ label }) => label.length > 24);
  // Both ways of drawing it are in the page, and two groups of buttons must not share a name.
  const cell = (row: TOption, column: TOption, name = "") => (
    <Hidden
      type={item.several ? "checkbox" : "radio"}
      name={`${item.id}-${row.id}${name}`}
      aria-label={`${row.label}: ${column.label}`}
      checked={isOn(row.id, column.id)}
      onChange={(event) => pick(row.id, column.id, event.target.checked)}
    />
  );
  return (
    <div
      role="group"
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      className="flex flex-col gap-5 @xl:gap-0"
    >
      {!isWide && (
        <div
          aria-hidden
          className="hidden items-end gap-2 border-b border-subtle pb-2 text-center text-body-xs-medium text-secondary @xl:grid"
          style={{ gridTemplateColumns: `minmax(8rem, 1.6fr) repeat(${columns.length}, minmax(0, 1fr))` }}
        >
          <span />
          {columns.map(({ id, label }) => (
            <span key={id} className="[overflow-wrap:anywhere]">
              {label}
            </span>
          ))}
        </div>
      )}
      {(item.rows ?? []).map((row) => (
        <div
          key={row.id}
          role={item.several ? "group" : "radiogroup"}
          aria-label={row.label}
          className={cn(
            "flex flex-col gap-2",
            isWide ? "@xl:py-3" : "@xl:grid @xl:items-center @xl:border-b @xl:border-subtle @xl:last:border-b-0"
          )}
          style={{ gridTemplateColumns: `minmax(8rem, 1.6fr) repeat(${columns.length}, minmax(0, 1fr))` }}
        >
          <span className="text-body-md-regular [overflow-wrap:anywhere] text-primary">{row.label}</span>
          <span className={cn("flex flex-wrap gap-2", !isWide && "@xl:hidden")}>
            {columns.map((column) => (
              <label key={column.id} className={cn(TOUCH, state(isOn(row.id, column.id)), "min-h-11 px-3 py-2")}>
                {cell(row, column)}
                {column.label}
              </label>
            ))}
          </span>
          {!isWide &&
            columns.map((column) => (
              <label
                key={column.id}
                className="hidden min-h-12 cursor-pointer place-items-center rounded-lg hover:bg-layer-transparent-hover has-focus-visible:ring-2 has-focus-visible:ring-accent-strong @xl:grid"
              >
                {cell(row, column, "-wide")}
                <Mark isRound={!item.several} isOn={isOn(row.id, column.id)} />
              </label>
            ))}
        </div>
      ))}
    </div>
  );
}

const FIELDS: Record<Exclude<TItem["type"], "section">, (props: TFieldProps) => ReactNode> = {
  short_text: TextField,
  long_text: TextField,
  email: TextField,
  phone: TextField,
  link: TextField,
  date: TextField,
  time: TextField,
  number: NumberField,
  choice: ChoiceField,
  choices: ChoiceField,
  dropdown: DropdownField,
  yes_no: YesNoField,
  scale: ScaleField,
  stars: StarsField,
  ranking: RankingField,
  table: TableField,
  file: FileField,
  person: PersonField,
};

/** Where the answer to one question is given. */
export function AnswerField(props: TFieldProps) {
  if (props.item.type === "section") return null;
  const Field = FIELDS[props.item.type];
  return <Field {...props} />;
}
