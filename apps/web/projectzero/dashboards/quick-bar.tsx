// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Icon } from "@makeplane/propel/components/icon";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { CalendarOutline, FilterOutline, ProjectsOutline, UserOutline } from "@makeplane/propel/icons";
import { Select, SelectTriggerChrome } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import useSize from "@/hooks/use-window-size";
import type { TConditionOption } from "@/projectzero/components/condition-builder/types";
import { DayField } from "@/projectzero/components/day-field";
import { FilterChips, MoreFilters, useFilterRow } from "./filter-row";
import type { TFilterRowProps } from "./filter-row";
import { NO_QUICK, ownDays, PERIODS, quickCount } from "./quick";
import type { TQuick } from "./quick";
import { useSourceProperties } from "./use-dashboard-properties";

type Props = TFilterRowProps & {
  quick: TQuick;
  onQuickChange: (next: TQuick) => void;
  /** At the end of the bar, such as when the numbers are from. */
  children?: ReactNode;
};
type TChoice = Pick<Props, "quick" | "onQuickChange">;

const OWN = "own";

/** "This month", or the two days that were chosen. */
export function usePeriodName() {
  const { t, currentLocale } = useTranslation();
  return (period: string) => {
    const days = ownDays(period);
    if (!days) return t(`pz-dashboards:quick.periods.${period || "any"}`);
    return new Intl.DateTimeFormat(currentLocale, {
      day: "numeric",
      month: "short",
      timeZone: "UTC",
      calendar: "gregory",
      numberingSystem: "latn",
    }).formatRange(new Date(days[0]), new Date(days[1]));
  };
}

function PeriodChoice({ quick, onQuickChange }: TChoice) {
  const { t } = useTranslation();
  const id = useId();
  const chosen = ownDays(quick.period);
  const [isOwn, setIsOwn] = useState(!!chosen);
  const [days, setDays] = useState<[string, string]>(chosen ?? ["", ""]);
  const change = (next: [string, string]) => {
    setDays(next);
    const period = next.join("..");
    if (ownDays(period)) onQuickChange({ ...quick, period });
  };
  return (
    <div className="flex flex-col gap-3">
      <RadioGroupField
        name={id}
        size="md"
        density="comfortable"
        label={t("pz-dashboards:quick.period")}
        value={isOwn ? OWN : quick.period}
        onValueChange={(period: string) => {
          setIsOwn(period === OWN);
          if (period !== OWN) onQuickChange({ ...quick, period });
        }}
      >
        <RadioGroupFieldOption value="" label={t("pz-dashboards:quick.periods.any")} />
        {PERIODS.map((period) => (
          <RadioGroupFieldOption key={period} value={period} label={t(`pz-dashboards:quick.periods.${period}`)} />
        ))}
        <RadioGroupFieldOption value={OWN} label={t("pz-dashboards:quick.periods.own")} />
      </RadioGroupField>
      {isOwn && (
        <div className="grid grid-cols-2 gap-2">
          {(["from", "to"] as const).map((end, index) => (
            <DayField
              key={end}
              label={t(`pz-dashboards:quick.${end}`)}
              value={days[index]}
              min={index ? days[0] : undefined}
              max={index ? undefined : days[1]}
              onChange={(day) => change(index ? [days[0], day] : [day, days[1]])}
            />
          ))}
        </div>
      )}
      <div className="border-t border-subtle pt-3">
        <SwitchField
          name={`${id}-compare`}
          size="md"
          switchSize="sm"
          label={t("pz-dashboards:quick.compare")}
          description={quick.period ? undefined : t("pz-dashboards:quick.compare_hint")}
          disabled={!quick.period}
          checked={!!quick.period && quick.compare}
          onCheckedChange={(compare) => onQuickChange({ ...quick, compare })}
        />
      </div>
    </div>
  );
}

function PeriodMenu({ quick, onQuickChange }: TChoice) {
  const { t } = useTranslation();
  const nameOf = usePeriodName();
  const name = quick.period ? nameOf(quick.period) : t("pz-dashboards:quick.period");
  return (
    <Popover>
      <PopoverTrigger
        render={
          <SelectTriggerChrome
            variant="select-md"
            prependIcon={<CalendarOutline />}
            isEmpty={!quick.period}
            className="w-auto max-w-72"
          >
            {quick.compare && quick.period ? t("pz-dashboards:quick.compared", { period: name }) : name}
          </SelectTriggerChrome>
        }
      />
      <PopoverContent side="bottom" align="start">
        <PopoverBody>
          <div className="w-64">
            <PeriodChoice quick={quick} onQuickChange={onQuickChange} />
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
}

function ManyChoice({
  kind,
  ids,
  options,
  onChange,
  wide,
}: {
  kind: "project" | "person";
  ids: string[];
  options: TConditionOption[];
  onChange: (ids: string[]) => void;
  wide?: boolean;
}) {
  const { t } = useTranslation();
  // One that this reader cannot open any more, or never could, is named the same as one that is gone.
  const known = new Map(options.map((option) => [option.id, option]));
  const chosen = ids.map((id) => known.get(id) ?? { id, label: t("pz-dashboards:quick.unknown") });
  return (
    <Select<TConditionOption>
      multiple
      value={chosen}
      getValues={() => options}
      getOptionValue={(option) => option.id}
      getOptionLabel={(option) => option.label}
      onChange={onChange}
      placeholder={t(`pz-dashboards:quick.${kind}`)}
    >
      <Select.Trigger
        variant="select-md"
        prependIcon={kind === "project" ? <ProjectsOutline /> : <UserOutline />}
        className={wide ? "w-full" : "w-auto max-w-56"}
        aria-label={t(`pz-dashboards:quick.${kind}`)}
      >
        <Select.Value>
          {(picked) => (
            <span className="truncate">
              {picked.length > 1
                ? t(`pz-dashboards:quick.${kind}s`, { count: picked.length })
                : ((picked as TConditionOption[])[0]?.label ?? t(`pz-dashboards:quick.${kind}`))}
            </span>
          )}
        </Select.Value>
      </Select.Trigger>
    </Select>
  );
}

/** What the reader chose for this visit: one bar that stays above the widgets, or one button on a phone. */
export function QuickBar({ quick, onQuickChange, children, ...filters }: Props) {
  const { t } = useTranslation();
  const isWide = useSize()[0] >= 768;
  const [isOpen, setIsOpen] = useState(false);
  const row = useFilterRow(filters);
  const properties = useSourceProperties("work_items");
  const optionsOf = (key: string) => properties.find((property) => property.key === key)?.options ?? [];
  const count = quickCount(quick) + row.visitChips.length;
  const clear = () => {
    onQuickChange(NO_QUICK);
    filters.onVisitFiltersChange({});
  };
  const projects = (wide?: boolean) => (
    <ManyChoice
      kind="project"
      wide={wide}
      ids={quick.projects}
      options={optionsOf("project_id")}
      onChange={(ids) => onQuickChange({ ...quick, projects: ids })}
    />
  );
  const people = (wide?: boolean) => (
    <ManyChoice
      kind="person"
      wide={wide}
      ids={quick.people}
      options={[{ id: "@me", label: t("pz-filters:me") }, ...optionsOf("assignee_id")]}
      onChange={(ids) => onQuickChange({ ...quick, people: ids })}
    />
  );
  const clearButton = count > 0 && (
    <Button variant="ghost" size="md" stretch="auto" label={t("pz-dashboards:quick.clear")} onClick={clear} />
  );

  return (
    <div
      role="region"
      aria-label={t("pz-dashboards:filters.label")}
      className="sticky top-0 z-20 border-b border-subtle bg-surface-1 px-page-x py-2"
    >
      <div className="flex min-h-7 items-center gap-2">
        {isWide ? (
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <PeriodMenu quick={quick} onQuickChange={onQuickChange} />
            {projects()}
            {people()}
            <MoreFilters {...row} />
            <FilterChips {...row} />
            {clearButton}
          </div>
        ) : (
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            icon={<Icon icon={FilterOutline} />}
            label={count ? t("pz-dashboards:quick.filters_count", { count }) : t("pz-dashboards:quick.filters")}
            onClick={() => setIsOpen(true)}
          />
        )}
        <div className="ms-auto flex min-w-0 shrink-0 items-center gap-2">{children}</div>
      </div>
      {!isWide && isOpen && (
        <Dialog open onOpenChange={setIsOpen}>
          <DialogContent size="md">
            <DialogMain>
              <DialogHeader>
                <DialogHeading>
                  <DialogTitle>{t("pz-dashboards:quick.filters")}</DialogTitle>
                </DialogHeading>
              </DialogHeader>
              <DialogBody>
                <div className="flex flex-col gap-5">
                  <PeriodChoice quick={quick} onQuickChange={onQuickChange} />
                  {projects(true)}
                  {people(true)}
                  <div className="flex flex-col items-start gap-2">
                    <FilterChips {...row} />
                    <MoreFilters {...row} />
                  </div>
                </div>
              </DialogBody>
            </DialogMain>
            <DialogActions>
              {clearButton}
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-dashboards:quick.show")}
                onClick={() => setIsOpen(false)}
              />
            </DialogActions>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
