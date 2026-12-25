// SPDX-License-Identifier: AGPL-3.0-only

import { useRef } from "react";
import { useParams } from "next/navigation";
import { Icon } from "@makeplane/propel/components/icon";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { CalendarOutline, HierarchyOutline, UserOutline } from "@makeplane/propel/icons";
import { DateRangeSelect, DateSelect } from "@plane/blocks/property-select";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { getDate, renderFormattedPayloadDate } from "@plane/utils";
import { useUserProfile } from "@/hooks/store/user";
import { ProjectService } from "@/services/project";
import { ME_TOKEN, MY_DEPARTMENT_TOKEN } from "./operators";
import type { TConditionDraftValue, TOperatorDef, TRelativeSpanValue, TRelativeUnit } from "./operators";
import type { TConditionOption, TConditionProperty } from "./types";

const projectService = new ProjectService();
const RELATIVE_UNITS: TRelativeUnit[] = ["d", "w", "m"];

type Props = {
  property: TConditionProperty;
  operator: TOperatorDef;
  value: TConditionDraftValue;
  onChange: (value: TConditionDraftValue) => void;
  index: number;
  disabled?: boolean;
  projectId?: string;
};

type TItemOption = { id: string; label: string; ref?: string };

export function ConditionValueInput({ property, operator, value, onChange, index, disabled, projectId }: Props) {
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  const { workspaceSlug: rawSlug } = useParams();
  const workspaceSlug = rawSlug ? rawSlug.toString() : undefined;
  const foundItemsRef = useRef<Map<string, TItemOption>>(new Map());

  const valueLabel = t("pz-filters:row.value", { index });
  const fromLabel = t("pz-filters:row.value_from", { index });
  const toLabel = t("pz-filters:row.value_to", { index });

  if (operator.valueKind === "none") return null;

  if (operator.valueKind === "multi_option") {
    const options = property.options ?? [];
    const selectedIds = Array.isArray(value) ? value : [];
    const selected = options.filter((option) => selectedIds.includes(option.id));
    return (
      <Select<TConditionOption>
        multiple
        value={selected}
        getValues={() => options}
        getOptionValue={(option) => option.id}
        getOptionLabel={(option) => option.label}
        getOptionIcon={(option) => (option.color ? <Swatch fill={option.color} /> : undefined)}
        onChange={(ids) => onChange(ids)}
        placeholder={valueLabel}
        pinSelected={false}
        disabled={disabled}
      >
        <Select.Trigger variant="select-md" className="w-auto max-w-64 min-w-36">
          <Select.Value>
            {(picked) =>
              picked.length > 0 ? (
                <span className="truncate">{(picked as TConditionOption[]).map((item) => item.label).join(", ")}</span>
              ) : (
                <span className="text-tertiary">{t("pz-filters:placeholders.select")}</span>
              )
            }
          </Select.Value>
        </Select.Trigger>
      </Select>
    );
  }

  if (operator.valueKind === "person") {
    const dynamicOptions: TConditionOption[] = [
      { id: ME_TOKEN, label: t("pz-filters:me") },
      { id: MY_DEPARTMENT_TOKEN, label: t("pz-filters:my_department") },
    ];
    const allOptions = [...dynamicOptions, ...(property.options ?? [])];
    const selectedIds = Array.isArray(value) ? value : [];
    const selected = allOptions.filter((option) => selectedIds.includes(option.id));
    return (
      <Select<TConditionOption>
        multiple
        value={selected}
        getValues={() => allOptions}
        getOptionValue={(option) => option.id}
        getOptionLabel={(option) => option.label}
        getOptionIcon={(option) =>
          option.id === ME_TOKEN ? (
            <Icon icon={UserOutline} size="sm" tint="tertiary" />
          ) : option.id === MY_DEPARTMENT_TOKEN ? (
            <Icon icon={HierarchyOutline} size="sm" tint="tertiary" />
          ) : undefined
        }
        onChange={(ids) => onChange(ids)}
        placeholder={valueLabel}
        pinSelected={false}
        disabled={disabled}
      >
        <Select.Trigger variant="select-md" className="w-auto max-w-64 min-w-36">
          <Select.Value>
            {(picked) =>
              picked.length > 0 ? (
                <span className="truncate">{(picked as TConditionOption[]).map((item) => item.label).join(", ")}</span>
              ) : (
                <span className="text-tertiary">{t("pz-filters:placeholders.select")}</span>
              )
            }
          </Select.Value>
        </Select.Trigger>
      </Select>
    );
  }

  if (operator.valueKind === "boolean") {
    const choices: TConditionOption[] = [
      { id: "true", label: t("pz-filters:yes") },
      { id: "false", label: t("pz-filters:no") },
    ];
    const selected = choices.find((choice) => choice.id === String(value === true)) ?? choices[0];
    return (
      <Select<TConditionOption>
        value={selected}
        getValues={() => choices}
        getOptionValue={(option) => option.id}
        getOptionLabel={(option) => option.label}
        onChange={(picked) => onChange(picked === "true")}
        placeholder={valueLabel}
        showSearch={false}
        pinSelected={false}
        disabled={disabled}
      >
        <Select.Trigger variant="select-md" className="w-auto min-w-24">
          <Select.Value />
        </Select.Trigger>
      </Select>
    );
  }

  if (operator.valueKind === "text") {
    const text = typeof value === "string" ? value : "";
    return (
      <div className="w-44 max-w-full min-w-0">
        <InputGroup size="md">
          <Input
            size="md"
            type="text"
            value={text}
            dir={text ? "auto" : undefined}
            aria-label={valueLabel}
            placeholder={t("pz-filters:placeholders.value")}
            disabled={disabled}
            onChange={(event) => onChange(event.target.value)}
          />
        </InputGroup>
      </div>
    );
  }

  if (operator.valueKind === "number") {
    const text = typeof value === "string" ? value : "";
    return (
      <div className="flex items-center gap-1.5">
        <div className="w-28 min-w-0">
          <InputGroup size="md">
            <Input
              size="md"
              type="text"
              inputMode="decimal"
              dir="ltr"
              value={text}
              aria-label={valueLabel}
              placeholder={t("pz-filters:placeholders.number")}
              disabled={disabled}
              onChange={(event) => onChange(event.target.value)}
            />
          </InputGroup>
        </div>
        {property.currency && <span className="text-body-xs-regular text-tertiary">{property.currency}</span>}
      </div>
    );
  }

  if (operator.valueKind === "number_range") {
    const [from = "", to = ""] = Array.isArray(value) ? value : ["", ""];
    return (
      <div className="flex flex-wrap items-center gap-1.5">
        <div className="w-24 min-w-0">
          <InputGroup size="md">
            <Input
              size="md"
              type="text"
              inputMode="decimal"
              dir="ltr"
              value={from}
              aria-label={fromLabel}
              placeholder={t("pz-filters:placeholders.from")}
              disabled={disabled}
              onChange={(event) => onChange([event.target.value, to])}
            />
          </InputGroup>
        </div>
        <span className="text-body-xs-regular text-tertiary">-</span>
        <div className="w-24 min-w-0">
          <InputGroup size="md">
            <Input
              size="md"
              type="text"
              inputMode="decimal"
              dir="ltr"
              value={to}
              aria-label={toLabel}
              placeholder={t("pz-filters:placeholders.to")}
              disabled={disabled}
              onChange={(event) => onChange([from, event.target.value])}
            />
          </InputGroup>
        </div>
        {property.currency && <span className="text-body-xs-regular text-tertiary">{property.currency}</span>}
      </div>
    );
  }

  if (operator.valueKind === "date") {
    const dateValue = typeof value === "string" && value ? (getDate(value) ?? null) : null;
    return (
      <div role="group" aria-label={valueLabel}>
        <DateSelect
          value={dateValue}
          onChange={(date) => onChange(date ? (renderFormattedPayloadDate(date) ?? "") : "")}
          placeholder={t("pz-filters:placeholders.date")}
          icon={<CalendarOutline />}
          weekStartsOn={profile?.start_of_the_week}
          variant="select-md"
          disabled={disabled}
          clearable
          clearLabel={t("pz-filters:clear")}
        />
      </div>
    );
  }

  if (operator.valueKind === "date_range") {
    const [from = "", to = ""] = Array.isArray(value) ? value : ["", ""];
    return (
      <div role="group" aria-label={valueLabel}>
        <DateRangeSelect
          value={{
            from: from ? (getDate(from) ?? null) : null,
            to: to ? (getDate(to) ?? null) : null,
          }}
          onChange={(range) =>
            onChange([
              range.from ? (renderFormattedPayloadDate(range.from) ?? "") : "",
              range.to ? (renderFormattedPayloadDate(range.to) ?? "") : "",
            ])
          }
          mergeDates
          placeholder={t("pz-filters:placeholders.date_range")}
          icon={<CalendarOutline />}
          weekStartsOn={profile?.start_of_the_week}
          variant="select-md"
          disabled={disabled}
          clearable
          clearLabel={t("pz-filters:clear")}
        />
      </div>
    );
  }

  if (operator.valueKind === "relative_span") {
    const span: TRelativeSpanValue =
      value && typeof value === "object" && !Array.isArray(value) && "count" in value ? value : { count: 7, unit: "d" };
    const unitOptions = RELATIVE_UNITS.map((unit) => ({
      id: unit,
      label: t(`pz-filters:units.${unit}`, { count: span.count }),
    }));
    const selectedUnit = unitOptions.find((option) => option.id === span.unit) ?? unitOptions[0];
    return (
      <div className="flex items-center gap-1.5">
        <div className="w-18 min-w-0">
          <InputGroup size="md">
            <Input
              size="md"
              type="number"
              inputMode="numeric"
              dir="ltr"
              min={1}
              max={999}
              value={String(span.count)}
              aria-label={t("pz-filters:row.count", { index })}
              disabled={disabled}
              onChange={(event) => {
                const parsed = Number.parseInt(event.target.value, 10);
                const clamped = Number.isNaN(parsed) ? 1 : Math.min(999, Math.max(1, parsed));
                onChange({ ...span, count: clamped });
              }}
            />
          </InputGroup>
        </div>
        <Select<{ id: string; label: string }>
          value={selectedUnit}
          getValues={() => unitOptions}
          getOptionValue={(option) => option.id}
          getOptionLabel={(option) => option.label}
          onChange={(unit) => onChange({ ...span, unit: unit as TRelativeUnit })}
          placeholder={t("pz-filters:row.unit", { index })}
          showSearch={false}
          pinSelected={false}
          disabled={disabled}
        >
          <Select.Trigger variant="select-md" className="w-auto min-w-20">
            <Select.Value />
          </Select.Trigger>
        </Select>
      </div>
    );
  }

  // Relation / item selector
  const selectedIds = Array.isArray(value) ? value : [];
  const selectedItems = selectedIds.map((id) => foundItemsRef.current.get(id) ?? { id, label: id });
  const searchItems = async ({ search = "" }: { search?: string }) => {
    if (!workspaceSlug || !projectId) return { results: [] };
    const items = await projectService.projectIssuesSearch(workspaceSlug, projectId, {
      search,
      workspace_search: true,
    });
    const results = items.map((item) => {
      const ref = `${item.project__identifier}-${item.sequence_id}`;
      const option: TItemOption = { id: item.id, label: item.name, ref };
      foundItemsRef.current.set(item.id, option);
      return option;
    });
    return { results };
  };

  return (
    <Select<TItemOption>
      multiple
      infinite
      value={selectedItems}
      getValues={searchItems}
      getOptionValue={(option) => option.id}
      getOptionLabel={(option) => (option.ref ? `${option.ref} ${option.label}` : option.label)}
      onChange={(ids) => onChange(ids)}
      placeholder={valueLabel}
      emptyMessage={t("pz-filters:placeholders.no_items")}
      pinSelected={false}
      disabled={disabled || !projectId}
    >
      <Select.Trigger variant="select-md" className="w-auto max-w-64 min-w-36">
        <Select.Value>
          {(picked) =>
            picked.length > 0 ? (
              <span className="truncate">
                {(picked as TItemOption[]).map((item) => item.ref ?? item.label).join(", ")}
              </span>
            ) : (
              <span className="text-tertiary">{t("pz-filters:placeholders.item")}</span>
            )
          }
        </Select.Value>
      </Select.Trigger>
    </Select>
  );
}
