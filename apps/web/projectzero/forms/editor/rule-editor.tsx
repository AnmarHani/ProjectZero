// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { AddOutline, CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { newCondition, opsOf, splice } from "../edit";
import { Shape } from "../shapes";
import type { TCondition, TItem, TOperand, TRule } from "../types";
import { NumberSetting } from "./fields";

type Props = {
  /** What a rule can ask about: the questions that come before. */
  questions: TItem[];
  value: TRule | null | undefined;
  onChange: (value: TRule | null) => void;
  /** Begins the first condition. */
  start: string;
  first: TItem | undefined;
};

const MOST = 10;

/** "Show it if …", in sentences that one chooses the parts of. */
export function RuleEditor({ questions, value: rule, onChange, start, first }: Props) {
  const { t } = useTranslation();
  const conditions = rule?.conditions ?? [];
  const write = (next: TCondition[]) =>
    onChange(next.length ? { match: rule?.match ?? "all", conditions: next } : null);
  const add = (item: TItem | undefined) => item && write([...conditions, newCondition(item)]);
  return (
    <div className="flex flex-col gap-3">
      {rule && conditions.length > 1 && (
        <SelectField
          size="lg"
          aria-label={t("pz-questionnaires:rule.match")}
          value={rule.match}
          options={(["all", "any"] as const).map((match) => ({
            value: match,
            label: t(`pz-questionnaires:rule.${match}`),
          }))}
          onValueChange={(match) => match && onChange({ ...rule, match: match as TRule["match"] })}
        />
      )}
      {conditions.map((condition, at) => (
        <Condition
          // oxlint-disable-next-line react/no-array-index-key -- conditions have no name of their own
          key={at}
          questions={questions}
          value={condition}
          onChange={(next) => write(splice(conditions, at, 1, next))}
          onRemove={() => write(splice(conditions, at, 1))}
        />
      ))}
      {conditions.length < MOST && (
        <div>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            icon={<Icon icon={AddOutline} />}
            label={conditions.length ? t("pz-questionnaires:rule.add") : start}
            onClick={() => add(first)}
          />
        </div>
      )}
    </div>
  );
}

type TConditionProps = {
  questions: TItem[];
  value: TCondition;
  onChange: (value: TCondition) => void;
  onRemove: () => void;
};

function Condition({ questions, value: condition, onChange, onRemove }: TConditionProps) {
  const { t } = useTranslation();
  const item = questions.find(({ id }) => id === condition.question);
  const nameOf = ({ title, type }: TItem) => title || t(`pz-questionnaires:type.${type}`);
  return (
    <div className="flex flex-col gap-2 not-first:border-t not-first:border-subtle not-first:pt-3">
      <div className="flex items-start gap-1">
        <div className="min-w-0 flex-1">
          <SelectField
            size="lg"
            aria-label={t("pz-questionnaires:rule.question")}
            // A question that was moved behind this one can no longer be asked about.
            placeholder={t("pz-questionnaires:rule.choose")}
            value={item ? condition.question : null}
            options={questions.map((one) => ({
              value: one.id,
              label: nameOf(one),
              icon: <Shape type={one.type} className="size-4 text-accent-primary" />,
            }))}
            onValueChange={(id) => {
              const chosen = questions.find((one) => one.id === id);
              if (chosen) onChange(newCondition(chosen));
            }}
          />
        </div>
        <IconButton
          variant="ghost"
          size="sm"
          aria-label={t("pz-questionnaires:rule.remove")}
          icon={<Icon icon={CloseOutline} tint="tertiary" />}
          onClick={onRemove}
        />
      </div>
      {item && (
        <SelectField
          size="lg"
          aria-label={t("pz-questionnaires:rule.compare")}
          value={condition.op}
          options={opsOf(item.type).map((op) => ({ value: op, label: t(`pz-questionnaires:rule.op.${op}`) }))}
          onValueChange={(op) => {
            if (!op) return;
            const isBare = op === "answered" || op === "empty";
            const wasBare = condition.op === "answered" || condition.op === "empty";
            const value = isBare ? null : wasBare ? newCondition(item).value : condition.value;
            onChange({ ...condition, op: op as TCondition["op"], value });
          }}
        />
      )}
      {item && condition.op !== "answered" && condition.op !== "empty" && (
        <Operand item={item} value={condition.value} onChange={(value) => onChange({ ...condition, value })} />
      )}
    </div>
  );
}

function Operand({ item, value, onChange }: { item: TItem; value: TOperand; onChange: (value: TOperand) => void }) {
  const { t } = useTranslation();
  const label = t("pz-questionnaires:rule.value");
  if (item.options) {
    const chosen = Array.isArray(value) ? value : [];
    const options = [
      ...item.options.map(({ id, label: name }, at) => ({
        id,
        name: name || t("pz-questionnaires:edit.option", { number: at + 1 }),
      })),
      ...(item.other ? [{ id: "other", name: t("pz-questionnaires:answer.other") }] : []),
    ];
    return (
      <div role="group" aria-label={label} className="flex max-h-56 flex-col gap-1 overflow-y-auto py-1">
        {options.map(({ id, name }) => (
          <CheckboxField
            key={id}
            size="md"
            label={name}
            checked={chosen.includes(id)}
            onCheckedChange={(isOn) => onChange(isOn ? [...chosen, id] : chosen.filter((one) => one !== id))}
          />
        ))}
      </div>
    );
  }
  if (item.type === "yes_no")
    return (
      <SelectField
        size="lg"
        aria-label={label}
        value={String(value)}
        options={[
          { value: "true", label: t("pz-questionnaires:answer.yes") },
          { value: "false", label: t("pz-questionnaires:answer.no") },
        ]}
        onValueChange={(next) => onChange(next === "true")}
      />
    );
  if (item.type === "number" || item.type === "scale" || item.type === "stars")
    return (
      <NumberSetting
        label={label}
        value={typeof value === "number" ? value : null}
        isWhole={item.type !== "number"}
        min={-1e15}
        onChange={onChange}
      />
    );
  return (
    <InputField
      size="lg"
      orientation="vertical"
      label={label}
      type={item.type === "date" || item.type === "time" ? item.type : "text"}
      maxLength={500}
      value={String(value ?? "")}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}
