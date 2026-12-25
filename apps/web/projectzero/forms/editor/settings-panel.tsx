// SPDX-License-Identifier: AGPL-3.0-only

import { useRef } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { TickOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn, useBrand } from "@plane/utils";
import { DEFAULT_COLOUR, readableInk } from "@/projectzero/brand/ink";
import { Shape } from "../shapes";
import type { TDefinition, TItem } from "../types";
import { NumberSetting, Pair, Part, Tiles } from "./fields";
import { RuleEditor } from "./rule-editor";

type TItemProps = {
  draft: TDefinition;
  item: TItem;
  onChange: (change: Partial<TItem>, step?: string) => void;
};

/** What a question can do beside its text and its options, which are written in the form itself. */
export function ItemSettings({ draft, item, onChange }: TItemProps) {
  const { t } = useTranslation();
  const at = draft.items.indexOf(item);
  const questions = draft.items.slice(0, at).filter(({ type }) => type !== "section");
  const isSection = item.type === "section";
  return (
    <div key={item.id} className="flex flex-col">
      <h2 className="flex items-center gap-2.5 px-4 pt-4 text-body-md-semibold text-primary">
        <Shape type={item.type} className="size-5 text-accent-primary" />
        {t(`pz-questionnaires:type.${item.type}`)}
      </h2>
      {!isSection && (
        <div className="px-2 py-2">
          <SwitchField
            size="md"
            switchSize="sm"
            label={t("pz-questionnaires:set.required")}
            checked={!!item.required}
            onCheckedChange={(required) => onChange({ required })}
          />
          {(item.type === "choice" || item.type === "choices" || item.type === "dropdown") && (
            <SwitchField
              size="md"
              switchSize="sm"
              label={t("pz-questionnaires:set.other")}
              checked={!!item.other}
              onCheckedChange={(other) => onChange({ other })}
            />
          )}
        </div>
      )}
      <Limits item={item} onChange={onChange} />
      {draft.quiz && item.right !== undefined && <Right item={item} onChange={onChange} />}
      <Part title={t("pz-questionnaires:rule.show")}>
        {questions.length ? (
          <RuleEditor
            questions={questions}
            first={questions.at(-1)}
            value={item.show_if}
            start={t("pz-questionnaires:rule.add")}
            onChange={(show_if) => onChange({ show_if })}
          />
        ) : (
          <p className="text-body-xs-regular text-secondary">{t("pz-questionnaires:rule.first")}</p>
        )}
      </Part>
      {!isSection && at < draft.items.length - 1 && (
        <Part title={t("pz-questionnaires:rule.end")} text={t("pz-questionnaires:rule.end_text")}>
          <RuleEditor
            questions={[...questions, item]}
            first={item}
            value={item.end_if}
            start={t("pz-questionnaires:rule.add")}
            onChange={(end_if) => onChange({ end_if })}
          />
        </Part>
      )}
    </div>
  );
}

const PATTERNS = ["any", "letters", "digits", "letters_digits"] as const;

function Limits({ item, onChange }: Omit<TItemProps, "draft">) {
  const { t } = useTranslation();
  const title = t("pz-questionnaires:set.answer");
  switch (item.type) {
    case "short_text":
    case "long_text":
      return (
        <Part title={title}>
          <Pair>
            <NumberSetting
              label={t("pz-questionnaires:set.shortest")}
              value={item.shortest}
              max={65536}
              onChange={(shortest) => onChange({ shortest }, "shortest")}
            />
            <NumberSetting
              label={t("pz-questionnaires:set.longest")}
              value={item.longest}
              min={1}
              max={65536}
              onChange={(longest) => onChange({ longest }, "longest")}
            />
          </Pair>
          {item.type === "short_text" && (
            <SelectField
              size="lg"
              label={t("pz-questionnaires:set.pattern")}
              value={item.pattern ?? "any"}
              options={PATTERNS.map((value) => ({ value, label: t(`pz-questionnaires:set.patterns.${value}`) }))}
              onValueChange={(value) => onChange({ pattern: value === "any" ? null : (value as TItem["pattern"]) })}
            />
          )}
        </Part>
      );
    case "choices":
      return (
        <Part title={title}>
          <Pair>
            <NumberSetting
              label={t("pz-questionnaires:set.at_least")}
              value={item.low as number | null}
              min={1}
              max={200}
              onChange={(low) => onChange({ low }, "low")}
            />
            <NumberSetting
              label={t("pz-questionnaires:set.at_most")}
              value={item.high as number | null}
              min={1}
              max={200}
              onChange={(high) => onChange({ high }, "high")}
            />
          </Pair>
        </Part>
      );
    case "number":
      return (
        <Part title={title}>
          <Pair>
            <NumberSetting
              label={t("pz-questionnaires:set.low")}
              value={item.low as number | null}
              isWhole={false}
              min={-1e15}
              onChange={(low) => onChange({ low }, "low")}
            />
            <NumberSetting
              label={t("pz-questionnaires:set.high")}
              value={item.high as number | null}
              isWhole={false}
              min={-1e15}
              onChange={(high) => onChange({ high }, "high")}
            />
          </Pair>
          <div className="-ms-2">
            <SwitchField
              size="md"
              switchSize="sm"
              label={t("pz-questionnaires:set.whole")}
              checked={!!item.whole}
              onCheckedChange={(whole) => onChange({ whole })}
            />
          </div>
        </Part>
      );
    case "date":
      return (
        <Part title={title}>
          {(["low", "high"] as const).map((key) => (
            <InputField
              key={key}
              size="lg"
              orientation="vertical"
              type="date"
              label={t(`pz-questionnaires:set.date_${key}`)}
              value={(item[key] as string | null) ?? ""}
              onChange={(event) => onChange({ [key]: event.target.value || null })}
            />
          ))}
        </Part>
      );
    case "scale":
      return (
        <Part title={t("pz-questionnaires:set.scale")}>
          <Tiles
            label={t("pz-questionnaires:set.scale")}
            columns="grid-cols-3"
            value={`${item.low}-${item.high}`}
            options={["1-5", "1-10", "0-10"].map((value) => ({
              value,
              label: t("pz-questionnaires:set.from_to", { low: value.split("-")[0], high: value.split("-")[1] }),
            }))}
            onChange={(value) => {
              const [low, high] = value.split("-").map(Number);
              onChange({ low, high });
            }}
          />
          {item.low === 0 && item.high === 10 && (
            <p className="text-body-xs-regular text-secondary">{t("pz-questionnaires:set.nps")}</p>
          )}
          {(["low_label", "high_label"] as const).map((key) => (
            <InputField
              key={key}
              size="lg"
              orientation="vertical"
              label={t(`pz-questionnaires:set.${key}`, { number: key === "low_label" ? item.low : item.high })}
              maxLength={100}
              value={item[key] ?? ""}
              onChange={(event) => onChange({ [key]: event.target.value }, key)}
            />
          ))}
        </Part>
      );
    case "stars":
      return (
        <Part title={t("pz-questionnaires:set.stars")}>
          <Tiles
            label={t("pz-questionnaires:set.stars")}
            columns="grid-cols-4"
            value={String(item.high)}
            options={["3", "5", "7", "10"].map((value) => ({ value, label: value }))}
            onChange={(high) => onChange({ high: Number(high) })}
          />
        </Part>
      );
    case "table":
      return (
        <Part title={title}>
          <Tiles
            label={title}
            columns="grid-cols-1"
            value={item.several ? "several" : "one"}
            options={(["one", "several"] as const).map((value) => ({
              value,
              label: t(`pz-questionnaires:set.table_${value}`),
            }))}
            onChange={(value) => onChange({ several: value === "several" })}
          />
        </Part>
      );
    case "file":
      return (
        <Part title={title} text={t("pz-questionnaires:set.file_text")}>
          <SelectField
            size="lg"
            label={t("pz-questionnaires:set.kinds")}
            value={item.kinds ?? "any"}
            options={(["any", "images", "documents"] as const).map((value) => ({
              value,
              label: t(`pz-questionnaires:set.kind.${value}`),
            }))}
            onValueChange={(kinds) => kinds && onChange({ kinds: kinds as TItem["kinds"] })}
          />
          <Tiles
            label={t("pz-questionnaires:set.most_files")}
            columns="grid-cols-3"
            value={String(item.most ?? 1)}
            options={[1, 3, 5].map((count) => ({
              value: String(count),
              label: t("pz-questionnaires:set.files", { count }),
            }))}
            onChange={(most) => onChange({ most: Number(most) })}
          />
        </Part>
      );
    default:
      return null;
  }
}

/** The right answer of a quiz question. That of a list is ticked in the list itself. */
function Right({ item, onChange }: Omit<TItemProps, "draft">) {
  const { t } = useTranslation();
  const { type, right } = item;
  return (
    <Part title={t("pz-questionnaires:quiz.right")} text={item.options ? t("pz-questionnaires:quiz.tick") : undefined}>
      {type === "yes_no" && (
        <Tiles
          label={t("pz-questionnaires:quiz.right")}
          columns="grid-cols-3"
          value={right === null ? "none" : String(right)}
          options={[
            { value: "true", label: t("pz-questionnaires:answer.yes") },
            { value: "false", label: t("pz-questionnaires:answer.no") },
            { value: "none", label: t("pz-questionnaires:quiz.none") },
          ]}
          onChange={(value) => onChange({ right: value === "none" ? null : value === "true" })}
        />
      )}
      {type === "number" && (
        <NumberSetting
          label={t("pz-questionnaires:quiz.right_number")}
          value={right as number | null}
          isWhole={false}
          min={-1e15}
          onChange={(value) => onChange({ right: value }, "right")}
        />
      )}
      {type === "short_text" && (
        <TextAreaField
          size="lg"
          label={t("pz-questionnaires:quiz.right_texts")}
          hint={t("pz-questionnaires:quiz.right_texts_hint")}
          rows={2}
          value={Array.isArray(right) ? right.join("\n") : ""}
          onChange={(event) => {
            const lines = event.target.value.split("\n").slice(0, 20);
            onChange({ right: lines.some((line) => line.trim()) ? lines : null }, "right");
          }}
        />
      )}
      {right !== null && (
        <NumberSetting
          label={t("pz-questionnaires:quiz.points")}
          value={item.points}
          max={1000}
          onChange={(points) => onChange({ points: points ?? 0 }, "points")}
        />
      )}
    </Part>
  );
}

const COLOURS = [
  "#0B6B6B",
  "#1D4E89",
  "#5B3E96",
  "#A8325E",
  "#B4431F",
  "#8A5A00",
  "#2F6B2F",
  "#F6BC52",
  "#F2A7B5",
  "#1F2937",
];

type TFormProps = {
  draft: TDefinition;
  onChange: (change: Partial<TDefinition>, step?: string) => void;
  endProblem?: string;
};

/** What is true of the whole form. */
export function FormSettings({ draft, onChange, endProblem }: TFormProps) {
  const { t } = useTranslation();
  const brand = useBrand();
  const picker = useRef<HTMLInputElement>(null);
  const own = brand.primary_color ?? DEFAULT_COLOUR;
  const isOwnChoice = draft.color !== null && !COLOURS.includes(draft.color.toUpperCase());
  const swatch = (colour: string, isOn: boolean, name: string, onClick: () => void) => (
    <button
      key={name}
      type="button"
      aria-pressed={isOn}
      aria-label={name}
      title={name}
      className={cn(
        "grid size-9 cursor-pointer place-items-center rounded-full outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-offset-2",
        isOn && "ring-offset-surface-1 ring-2 ring-strong ring-offset-2"
      )}
      style={{ backgroundColor: colour, color: readableInk(colour) }}
      onClick={onClick}
    >
      {isOn && <TickOutline aria-hidden className="size-4" />}
    </button>
  );
  return (
    <div className="flex flex-col">
      <h2 className="p-4 text-body-md-semibold text-primary">{t("pz-questionnaires:set.form")}</h2>
      <Part title={t("pz-questionnaires:set.paging")}>
        <Tiles
          label={t("pz-questionnaires:set.paging")}
          columns="grid-cols-1"
          value={draft.paging}
          options={(["all", "one"] as const).map((value) => ({
            value,
            label: t(`pz-questionnaires:set.paging_${value}`),
            text: t(`pz-questionnaires:set.paging_${value}_text`),
          }))}
          onChange={(paging) => onChange({ paging })}
        />
      </Part>
      <Part title={t("pz-questionnaires:set.colour")}>
        <div className="flex flex-wrap gap-2.5">
          {swatch(own, draft.color === null, t("pz-questionnaires:set.colour_own"), () => onChange({ color: null }))}
          {COLOURS.filter((colour) => colour !== own.toUpperCase()).map((colour) =>
            swatch(colour, draft.color?.toUpperCase() === colour, colour, () => onChange({ color: colour }))
          )}
          {isOwnChoice && swatch(draft.color!, true, draft.color!, () => picker.current?.click())}
          <button
            type="button"
            className="min-h-9 cursor-pointer rounded-md px-2 text-body-sm-medium text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
            onClick={() => picker.current?.click()}
          >
            {t("pz-questionnaires:set.colour_other")}
          </button>
          <input
            ref={picker}
            type="color"
            tabIndex={-1}
            aria-hidden
            className="sr-only"
            value={draft.color ?? own}
            onChange={(event) => onChange({ color: event.target.value.toUpperCase() }, "color")}
          />
        </div>
      </Part>
      <Part title={t("pz-questionnaires:set.language")} text={t("pz-questionnaires:set.language_text")}>
        <Tiles
          label={t("pz-questionnaires:set.language")}
          value={draft.language}
          options={[
            { value: "en", label: "English" },
            { value: "ar", label: "العربية" },
          ]}
          onChange={(language) => onChange({ language: language as TDefinition["language"] })}
        />
      </Part>
      <Part title={t("pz-questionnaires:quiz.title")} text={t("pz-questionnaires:quiz.text")}>
        <Tiles
          label={t("pz-questionnaires:quiz.title")}
          columns="grid-cols-1"
          value={draft.quiz ?? "off"}
          options={(["off", "at_once", "later"] as const).map((value) => ({
            value,
            label: t(`pz-questionnaires:quiz.${value}`),
          }))}
          onChange={(quiz) => onChange({ quiz: quiz === "off" ? null : quiz })}
        />
      </Part>
      <Part title={t("pz-questionnaires:set.end")}>
        <TextAreaField
          size="lg"
          label={t("pz-questionnaires:set.end_text")}
          placeholder={t("pz-questionnaires:end.thanks")}
          rows={3}
          maxLength={2000}
          value={draft.end.text}
          onChange={(event) => onChange({ end: { ...draft.end, text: event.target.value } }, "end-text")}
        />
        <InputField
          size="lg"
          orientation="vertical"
          type="url"
          dir="ltr"
          label={t("pz-questionnaires:set.end_url")}
          hint={t("pz-questionnaires:set.end_url_hint")}
          error={endProblem}
          placeholder="https://"
          maxLength={1000}
          value={draft.end.url}
          onChange={(event) => onChange({ end: { ...draft.end, url: event.target.value } }, "end-url")}
        />
      </Part>
    </div>
  );
}
