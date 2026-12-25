// SPDX-License-Identifier: AGPL-3.0-only

import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { COLUMN_KINDS, type TColumn, type TColumnKind, type TOrder, type TSheetLook } from "./service";

const ORDERS: TOrder[] = ["dmy", "mdy"];

type Props = {
  look: TSheetLook;
  title: string;
  withAnswers: boolean;
  isLooking: boolean;
  refused: string;
  onTitle: (title: string) => void;
  onAnswers: (withAnswers: boolean) => void;
  onChange: (columns: TColumn[] | undefined, sheet?: string) => void;
};

/** What becomes of a file: the kind of each question, and whether the answers come along. */
export function SheetCheck(props: Props) {
  const { look, title, withAnswers, isLooking, refused, onTitle, onAnswers, onChange } = props;
  const { t } = useTranslation();
  const { columns, questions, sheets, sheet, rows } = look;
  const change = (at: number, given: Partial<TColumn>) =>
    onChange(columns?.map((column) => (column.at === at ? { ...column, ...given } : column)));
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end gap-4 [&>*:first-child]:min-w-56 [&>*:first-child]:flex-1">
        <InputField
          size="md"
          orientation="vertical"
          label={t("pz-questionnaires:import.name")}
          value={title}
          maxLength={300}
          dir="auto"
          onChange={(event) => onTitle(event.target.value)}
        />
        {sheets.length > 1 && (
          <SelectField<string>
            label={t("pz-questionnaires:import.sheet")}
            size="md"
            width="fit"
            options={sheets.map((name) => ({ value: name, label: name }))}
            value={sheet}
            onValueChange={(next) => next && next !== sheet && onChange(undefined, next)}
          />
        )}
      </div>
      {refused && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {refused}
        </p>
      )}
      {columns && (
        <section className="flex flex-col gap-2">
          <h3 className="text-body-sm-medium text-primary">{t("pz-questionnaires:import.columns")}</h3>
          <ul
            aria-busy={isLooking}
            className={cn("flex flex-col divide-y divide-subtle rounded-lg border border-subtle", {
              "opacity-60": isLooking,
            })}
          >
            {columns.map((column) => (
              <ColumnRow key={column.at} column={column} change={(given) => change(column.at, given)} />
            ))}
          </ul>
        </section>
      )}
      {questions && <Questions questions={questions} />}
      {columns && rows > 0 && (
        <SwitchField
          size="md"
          switchSize="sm"
          label={t("pz-questionnaires:import.answers", { count: rows })}
          description={t("pz-questionnaires:import.closed")}
          checked={withAnswers}
          onCheckedChange={onAnswers}
        />
      )}
    </div>
  );
}

function ColumnRow({ column, change }: { column: TColumn; change: (given: Partial<TColumn>) => void }) {
  const { t } = useTranslation();
  const { name, type, order, options, examples, left_out: leftOut } = column;
  const isLeftOut = type === "skip";
  const under = options.length ? options : examples;
  return (
    <li className="flex flex-col gap-2 px-3 py-2.5 sm:flex-row sm:items-center sm:gap-4">
      <div className={cn("min-w-0 flex-1", { "opacity-60": isLeftOut })}>
        <p className="text-body-sm-medium break-words text-primary">
          <bdi>{name}</bdi>
        </p>
        {under.length > 0 && (
          <p className="truncate text-body-xs-regular text-tertiary">
            <bdi>{under.slice(0, 6).join(t("pz-questionnaires:comma"))}</bdi>
          </p>
        )}
        {leftOut > 0 && (
          <p className="text-body-xs-regular text-warning-primary">
            {t("pz-questionnaires:import.left_out", { count: leftOut })}
          </p>
        )}
      </div>
      <div className="flex flex-col gap-2 sm:w-52 [&_button]:w-full">
        <SelectField<TColumnKind>
          aria-label={t("pz-questionnaires:import.kind_of", { column: name })}
          size="md"
          width="fit"
          options={[
            ...COLUMN_KINDS.map((kind) => ({ value: kind, label: t(`pz-questionnaires:type.${kind}`) })),
            { value: "sent_at", label: t("pz-questionnaires:import.sent_at") },
            { value: "skip", label: t("pz-questionnaires:import.skip") },
          ]}
          value={type}
          onValueChange={(next) => next && next !== type && change({ type: next })}
        />
        {order && (
          <SelectField<TOrder>
            aria-label={t("pz-questionnaires:import.order_of", { column: name })}
            size="md"
            width="fit"
            options={ORDERS.map((each) => ({ value: each, label: t(`pz-questionnaires:import.order.${each}`) }))}
            value={order}
            onValueChange={(next) => next && next !== order && change({ order: next })}
          />
        )}
      </div>
    </li>
  );
}

export function Questions({ questions }: { questions: NonNullable<TSheetLook["questions"]> }) {
  const { t } = useTranslation();
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-body-sm-medium text-primary">
        {t("pz-questionnaires:import.questions", {
          count: questions.filter(({ type }) => type !== "section").length,
        })}
      </h3>
      <ol className="flex max-h-72 flex-col divide-y divide-subtle overflow-y-auto rounded-lg border border-subtle">
        {questions.map(({ title, type }, at) => (
          // oxlint-disable-next-line react/no-array-index-key -- two questions can have one title, and none moves
          <li key={at} className="flex items-baseline justify-between gap-4 px-3 py-2">
            <span className="min-w-0 text-body-sm-regular break-words text-primary">
              <bdi>{title || t("pz-questionnaires:type.section")}</bdi>
            </span>
            <span className="shrink-0 text-body-xs-regular text-tertiary">{t(`pz-questionnaires:type.${type}`)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
