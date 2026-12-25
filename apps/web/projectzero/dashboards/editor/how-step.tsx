// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import { isEqual } from "lodash-es";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { ChevronDownOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { canSegment } from "../chart-display";
import { WidgetDrawing } from "../drawing";
import { goodOf } from "../good";
import type { TGood } from "../good";
import { MOST_PARTS } from "../series";
import type { TCardKind, TCardSpec } from "../types";
import { MeasureChoice, SecondMeasure } from "./calculate";
import { Choice, Problem, Step } from "./choice";
import { ComparisonSettings } from "./comparison-settings";
import { GroupByChoice } from "./group-by";
import { looksFor } from "./questions";
import type { TLook, TQuestion } from "./questions";
import { NumberSetting, RecordSettings } from "./record-settings";
import type { TSourceKeys } from "./source-keys";
import { loadsFor, SORTS, WEEKS } from "./spec";
import type { TSource } from "./spec";

type Props = {
  question: TQuestion;
  kind: TCardKind;
  spec: TCardSpec;
  source: TSource;
  keys: TSourceKeys;
  fieldsReady: boolean;
  errors: Record<string, string>;
  onLook: (look: TLook) => void;
  onChange: (patch: Partial<TCardSpec>) => void;
};

/** What stands under "More" opens by itself when something is wrong there. */
const IN_MORE = /^spec\.(measures\.1|combine|compare|limit)/;
const SHOW = ["projects", "tasks"] as const;
const GOOD: TGood[] = ["up", "down", "neither"];
const NO_COMPARISON = new Set<TSource>(["project_budgets", "availability", "request_ratings"]);

function Looks({ question, kind, spec, onLook }: Pick<Props, "question" | "kind" | "spec" | "onLook">) {
  const { t } = useTranslation();
  const id = useId();
  const looks = looksFor(question).filter(({ display }) => display !== "battery" || canSegment(spec));
  if (looks.length < 2) return null;
  return (
    <fieldset className="grid grid-cols-3 gap-2">
      <legend className="mb-1 text-body-xs-medium text-secondary">{t("pz-dashboards:display.label")}</legend>
      {looks.map((look) => {
        const name = look.display ?? look.kind;
        const isChosen = look.kind === kind && look.display === spec.display;
        return (
          <label
            key={name}
            className={cn(
              "flex min-w-0 cursor-pointer flex-col gap-1.5 rounded-lg border p-1.5 transition-colors has-focus-visible:ring-2 has-focus-visible:ring-accent-strong",
              isChosen ? "border-accent-strong bg-accent-subtle" : "border-subtle bg-layer-1 hover:border-strong"
            )}
          >
            <input type="radio" name={id} checked={isChosen} className="sr-only" onChange={() => onLook(look)} />
            <WidgetDrawing {...look} group={spec.group_by?.key} className="h-10 w-full rounded-md bg-layer-2" />
            <span className="text-center text-body-2xs-medium text-secondary">
              {t(`pz-dashboards:display.look.${name}`)}
            </span>
          </label>
        );
      })}
      {(kind === "pie" || (kind === "bar" && !spec.display && !spec.group_by?.bucket)) &&
        spec.display !== "battery" && (
          <p className="col-span-full text-caption-md-regular text-tertiary">
            {t(`pz-dashboards:display.turns.${kind}`, { most: MOST_PARTS })}
          </p>
        )}
    </fieldset>
  );
}

/** What a workload adds up. Hours of a person's own field count like the estimate. */
function LoadChoice({ spec, source, keys, onChange }: Pick<Props, "spec" | "source" | "keys" | "onChange">) {
  const { t } = useTranslation();
  const own = source === "work_items" ? keys.measures.filter((item) => item.isCustom) : [];
  const loads = [
    ...loadsFor(source).map((measure) => ({
      measure,
      id: measure.fn === "count" ? "count" : measure.key,
      label:
        measure.fn === "count" ? t("pz-dashboards:editor.load_count") : t(`pz-dashboards:editor.keys.${measure.key}`),
    })),
    ...own.map(({ key, label }) => ({ measure: { fn: "sum" as const, key }, id: key, label })),
  ];
  if (loads.length < 2) return null;
  return (
    <Choice
      label={t("pz-dashboards:editor.load")}
      value={loads.find(({ measure }) => isEqual(measure, spec.measures?.[0]))?.id}
      options={loads}
      onChange={(id) => {
        const chosen = loads.find((load) => load.id === id);
        if (chosen) onChange({ measures: [chosen.measure] });
      }}
    />
  );
}

/** The third step: the look, what is measured, and the order. What few people need waits under "More". */
export function HowStep({ question, kind, spec, source, keys, fieldsReady, errors, onLook, onChange }: Props) {
  const { t } = useTranslation();
  const measures = spec.measures ?? [{ fn: "count" as const }];
  const isGrouped = !!spec.group_by;
  const isRecords = kind === "task_list" || kind === "calendar";
  const isPlan = kind === "timeline" || kind === "workload";
  const canCompare = kind === "number" && !NO_COMPARISON.has(source);
  const canFollow = !isRecords && !isPlan && keys.dates.some((date) => !date.isCustom);
  const hasMore = !!measures[1] || !!spec.compare || !!spec.good || spec.period !== undefined;
  const [isOpen, setIsOpen] = useState(hasMore);
  const showsMore = isOpen || Object.entries(errors).some(([path, text]) => !!text && IN_MORE.test(path));
  const numberProps = (key: "weeks" | "limit" | "per_day", range: readonly [number, number]) => ({
    range,
    value: spec[key],
    error: errors[`spec.${key}`],
    onChange: (value: number | undefined) => onChange({ [key]: value }),
  });

  return (
    <Step title={t("pz-dashboards:editor.steps.how")}>
      <Looks question={question} kind={kind} spec={spec} onLook={onLook} />
      {isRecords && <RecordSettings kind={kind} dates={keys.dates} spec={spec} errors={errors} onChange={onChange} />}
      {!isRecords && !isPlan && (
        <MeasureChoice
          index={0}
          measure={measures[0]}
          measureKeys={keys.measures}
          fieldsReady={fieldsReady}
          errors={errors}
          onChange={(next) => onChange({ measures: [next, ...measures.slice(1)] })}
        />
      )}
      {spec.group_by && (
        <GroupByChoice
          value={spec.group_by}
          groupKeys={keys.groups.filter(
            (item) => item.isDate === (question === "changes") || item.key === spec.group_by?.key
          )}
          fieldsReady={fieldsReady}
          errors={errors}
          onChange={(group_by) => onChange({ group_by })}
        />
      )}
      {isGrouped && !spec.group_by?.bucket && (
        <Choice
          label={t("pz-dashboards:editor.sort")}
          value={spec.sort}
          options={SORTS.map((id) => ({ id, label: t(`pz-dashboards:editor.sorts.${id}`) }))}
          error={errors["spec.sort"]}
          onChange={(sort) => onChange({ sort })}
        />
      )}
      {(kind === "progress" || kind === "goal") && measures.length === 1 && (
        <NumberSetting
          label={t("pz-dashboards:editor.target")}
          value={spec.target}
          error={errors["spec.target"]}
          onChange={(target) => onChange({ target: target ?? null })}
        />
      )}
      {kind === "timeline" && (
        <Choice
          label={t("pz-dashboards:editor.show")}
          value={spec.show}
          options={SHOW.map((id) => ({ id, label: t(`pz-dashboards:editor.shows.${id}`) }))}
          onChange={(show) => onChange({ show })}
        />
      )}
      {kind === "workload" && <LoadChoice spec={spec} source={source} keys={keys} onChange={onChange} />}
      {kind === "workload" && measures[0].fn === "count" && (
        <NumberSetting label={t("pz-dashboards:editor.per_day")} {...numberProps("per_day", [1, 20])} />
      )}
      {(kind === "timeline" || kind === "workload") && (
        <NumberSetting
          label={t("pz-dashboards:editor.weeks")}
          {...numberProps("weeks", [WEEKS[kind][0], WEEKS[kind][1]])}
        />
      )}

      {kind !== "workload" && kind !== "calendar" && (
        <div className="flex flex-col gap-3">
          <Button
            variant="ghost"
            size="md"
            stretch="full"
            aria-expanded={showsMore}
            icon={<Icon icon={ChevronDownOutline} />}
            label={t("pz-dashboards:editor.more")}
            onClick={() => setIsOpen(!showsMore)}
          />
          {showsMore && (
            <>
              {(kind === "task_list" || kind === "timeline") && (
                <NumberSetting label={t("pz-dashboards:widgets.limit")} {...numberProps("limit", [5, 50])} />
              )}
              {!isRecords && !isPlan && kind !== "pie" && kind !== "goal" && (
                <SecondMeasure
                  measures={measures}
                  combine={spec.combine ?? null}
                  measureKeys={keys.measures}
                  fieldsReady={fieldsReady}
                  errors={errors}
                  onChange={(next) =>
                    onChange({
                      ...next,
                      // A part of a whole has the whole as its second value, so it needs no target.
                      ...(kind === "progress" && { target: next.measures.length === 2 ? null : 100 }),
                    })
                  }
                />
              )}
              {canCompare && (
                <ComparisonSettings
                  source={source}
                  value={spec.compare}
                  error={errors["spec.compare"] || errors["spec.compare.days"] || errors["spec.compare.date_key"]}
                  onChange={(compare) => onChange({ compare })}
                />
              )}
              {canFollow && !spec.group_by?.bucket && (
                <Choice
                  label={t("pz-dashboards:editor.period")}
                  value={spec.period === undefined ? "auto" : spec.period || "never"}
                  options={[
                    { id: "auto", label: t("pz-dashboards:editor.period_auto") },
                    ...keys.dates.filter((date) => !date.isCustom).map(({ key, label }) => ({ id: key, label })),
                    { id: "never", label: t("pz-dashboards:editor.period_never") },
                  ]}
                  hint={t("pz-dashboards:editor.period_hint")}
                  onChange={(id) => onChange({ period: id === "auto" ? undefined : id === "never" ? "" : id })}
                />
              )}
              {kind === "number" && (
                <Choice
                  label={t("pz-dashboards:editor.good")}
                  value={goodOf(spec)}
                  options={GOOD.map((id) => ({ id, label: t(`pz-dashboards:editor.goods.${id}`) }))}
                  onChange={(good) => onChange({ good })}
                />
              )}
            </>
          )}
        </div>
      )}
      <Problem text={errors["spec.measures"]} />
    </Step>
  );
}
