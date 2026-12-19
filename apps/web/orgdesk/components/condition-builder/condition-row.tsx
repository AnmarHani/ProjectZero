// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { operatorDefFor, operatorsFor } from "./operators";
import type { TConditionDraftValue, TOperatorDef, TOperatorId } from "./operators";
import type { TConditionProperty } from "./types";
import { ConditionValueInput } from "./value-input";

export type TDraftCondition = {
  id: string;
  kind: "condition";
  propertyKey: string;
  operatorId: TOperatorId;
  value: TConditionDraftValue;
};

type Props = {
  row: TDraftCondition;
  index: number;
  properties: TConditionProperty[];
  onChange: (next: TDraftCondition) => void;
  onRemove: () => void;
  disabled?: boolean;
  projectId?: string;
};

export function ConditionRow({ row, index, properties, onChange, onRemove, disabled, projectId }: Props) {
  const { t } = useTranslation();
  const property = properties.find((item) => item.key === row.propertyKey) ?? properties[0];
  if (!property) return null;

  const operators = operatorsFor(property);
  const operator = operatorDefFor(property, row.operatorId) ?? operators[0];
  const operatorLabel = (item: TOperatorDef) => t(item.labelKey);

  const handlePropertyChange = (nextKey: string) => {
    const nextProperty = properties.find((item) => item.key === nextKey);
    if (!nextProperty) return;
    const nextOperator = operatorsFor(nextProperty)[0];
    onChange({
      ...row,
      propertyKey: nextProperty.key,
      operatorId: nextOperator.id,
      value: nextOperator.defaultValue,
    });
  };

  const handleOperatorChange = (nextOpId: string) => {
    const nextOperator = operatorDefFor(property, nextOpId as TOperatorId);
    if (!nextOperator) return;
    const keepValue = nextOperator.valueKind === operator.valueKind;
    onChange({
      ...row,
      operatorId: nextOperator.id,
      value: keepValue ? row.value : nextOperator.defaultValue,
    });
  };

  const removeLabel = property
    ? t("od-filters:row.remove", { index, property: property.label })
    : t("od-filters:row.remove_fallback", { index });

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-md bg-transparent py-0.5">
      <Select<TConditionProperty>
        value={property}
        getValues={() => properties}
        getOptionValue={(item) => item.key}
        getOptionLabel={(item) => item.label}
        getOptionIcon={(item) => (item.icon ? <Icon icon={item.icon} size="sm" tint="tertiary" /> : undefined)}
        onChange={handlePropertyChange}
        placeholder={t("od-filters:row.property", { index })}
        pinSelected={false}
        disabled={disabled}
      >
        <Select.Trigger variant="select-md" className="w-auto max-w-52 min-w-36">
          <Select.Value />
        </Select.Trigger>
      </Select>

      <Select<TOperatorDef>
        value={operator}
        getValues={() => operators}
        getOptionValue={(item) => item.id}
        getOptionLabel={operatorLabel}
        onChange={handleOperatorChange}
        placeholder={t("od-filters:row.operator", { index })}
        showSearch={false}
        pinSelected={false}
        disabled={disabled}
      >
        <Select.Trigger variant="select-md" className="w-auto min-w-28">
          <Select.Value />
        </Select.Trigger>
      </Select>

      <ConditionValueInput
        property={property}
        operator={operator}
        value={row.value}
        onChange={(nextValue) => onChange({ ...row, value: nextValue })}
        index={index}
        disabled={disabled}
        projectId={projectId}
      />

      {!disabled && (
        <div className="ms-auto shrink-0">
          <IconButton
            variant="ghost"
            size="sm"
            icon={<Icon icon={CloseOutline} size="sm" />}
            aria-label={removeLabel}
            onClick={onRemove}
          />
        </div>
      )}
    </div>
  );
}
