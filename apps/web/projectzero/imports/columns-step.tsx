// SPDX-License-Identifier: AGPL-3.0-only

import { Fragment, useId } from "react";
import { Button } from "@makeplane/propel/components/button";
import { ComboboxField } from "@makeplane/propel/components/combobox-field";
import { useFilter } from "@makeplane/propel/components/combobox";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { isolated } from "@/projectzero/i18n/label";
import { NEW, answerTo, byColumn, readAgain, withDates, withField, withNames } from "./options";
import type { TDateOrder, TImportOptions, TImportReview, TUnknownName } from "./service";

const LEFT_OUT = "left_out";
const EMPTY = "empty";
const ENCODINGS = ["utf-8", "utf-16", "windows-1256", "windows-1252"];
const SEPARATORS: Record<string, string> = { ",": "comma", ";": "semicolon", "\t": "tab", "|": "bar" };
const ORDERS: TDateOrder[] = ["dmy", "mdy"];

type Props = { review: TImportReview; options: TImportOptions; onChange: (options: TImportOptions) => void };

/** The second step: how the file is read, the field of each column, and what unknown names in it mean. */
export function ColumnsStep({ review, options, onChange }: Props) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-6">
      <Reading review={review} options={options} onChange={onChange} />
      <Fields review={review} options={options} onChange={onChange} />
      {byColumn(review.unknown).map(({ column, names }) => (
        <Names
          key={column}
          title={t("pz-imports:names.title", { column: isolated(review.columns[column].name), count: names.length })}
          names={names}
          choices={review.choices[names[0].field] ?? []}
          options={options}
          onChange={(answers) => onChange(withNames(options, column, answers))}
        />
      ))}
    </div>
  );
}

function Reading({ review, options, onChange }: Props) {
  const { t } = useTranslation();
  const { kind, sheets, sheet, encoding, separator } = review.sheet;
  if (kind === "xlsx" && sheets.length < 2) return null;
  return (
    <section className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-4 [&_button]:max-w-full">
        {kind === "xlsx" && (
          <SelectField<string>
            label={t("pz-imports:reading.sheet")}
            size="md"
            width="fit"
            options={sheets.map((name) => ({ value: name, label: name }))}
            value={sheet}
            onValueChange={(next) => next && onChange(readAgain(options, { sheet: next }))}
          />
        )}
        {kind === "csv" && (
          <>
            <SelectField<string>
              label={t("pz-imports:reading.separator")}
              size="md"
              width="fit"
              options={Object.entries(SEPARATORS).map(([value, name]) => ({
                value,
                label: t(`pz-imports:reading.separators.${name}`),
              }))}
              value={separator}
              onValueChange={(next) => next && onChange(readAgain(options, { separator: next }))}
            />
            <SelectField<string>
              label={t("pz-imports:reading.encoding")}
              size="md"
              width="fit"
              options={ENCODINGS.map((value) => ({ value, label: t(`pz-imports:reading.encodings.${value}`) }))}
              value={encoding}
              onValueChange={(next) => next && onChange(readAgain(options, { encoding: next }))}
            />
          </>
        )}
      </div>
      {kind === "csv" && <p className="text-body-xs-regular text-tertiary">{t("pz-imports:reading.encoding_about")}</p>}
    </section>
  );
}

function Fields({ review, options, onChange }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const fields = (isCustom: boolean) =>
    review.fields
      .filter(({ is_custom }) => is_custom === isCustom)
      .map(({ key, label }) => ({
        value: key,
        label: key === "title" ? t("pz-imports:columns.needed", { label }) : label,
      }));
  const choices = [
    { value: LEFT_OUT, label: t("pz-imports:columns.leave_out") },
    { key: "own", label: t("pz-imports:columns.fields"), options: fields(false) },
    { key: "custom", label: t("pz-imports:columns.custom_fields"), options: fields(true) },
  ];
  return (
    <section aria-labelledby={id} className="flex flex-col gap-2">
      <div>
        <h3 id={id} className="text-body-sm-medium text-primary">
          {t("pz-imports:columns.title")}
        </h3>
        <p className="text-body-xs-regular text-tertiary">{t("pz-imports:columns.about")}</p>
      </div>
      <ul className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle">
        {review.columns.map(({ index, name, samples, asks_order }) => {
          return (
            <li key={index} className="flex flex-col gap-2 px-3 py-2.5 sm:flex-row sm:items-center sm:gap-4">
              <div className="min-w-0 flex-1">
                <p className="truncate text-body-sm-medium text-primary">
                  <bdi>{name}</bdi>
                </p>
                <p className="truncate text-body-xs-regular text-tertiary [unicode-bidi:isolate]">
                  {samples.length
                    ? samples.map((sample, at) => (
                        <Fragment key={sample}>
                          {at > 0 && " · "}
                          <bdi>{sample}</bdi>
                        </Fragment>
                      ))
                    : t("pz-imports:columns.empty")}
                </p>
              </div>
              <div className="flex flex-col gap-2 sm:w-72 [&_button]:w-full">
                <SelectField<string>
                  aria-label={t("pz-imports:columns.field_of", { column: name })}
                  size="md"
                  width="fit"
                  options={choices}
                  value={options.columns?.[index] ?? LEFT_OUT}
                  onValueChange={(field) =>
                    field && onChange(withField(options, index, field === LEFT_OUT ? null : field))
                  }
                />
                {asks_order && (
                  <SelectField<TDateOrder>
                    aria-label={t("pz-imports:columns.order_of", { column: name })}
                    placeholder={t("pz-imports:columns.order")}
                    size="md"
                    width="fit"
                    options={ORDERS.map((order) => ({ value: order, label: t(`pz-imports:columns.orders.${order}`) }))}
                    value={options.dates[index] ?? null}
                    onValueChange={(order) => order && onChange(withDates(options, index, order))}
                    error={options.dates[index] ? undefined : t("pz-imports:columns.order_needed")}
                  />
                )}
              </div>
            </li>
          );
        })}
      </ul>
      {!review.has_title && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {t("pz-imports:columns.no_title")}
        </p>
      )}
    </section>
  );
}

type TNames = {
  title: string;
  names: TUnknownName[];
  choices: { id: string; label: string }[];
  options: TImportOptions;
  onChange: (answers: Record<string, string>) => void;
};

/** What the names of one column mean: something that is there, something new, or nothing. */
function Names({ title, names, choices, options, onChange }: TNames) {
  const { t } = useTranslation();
  const { contains } = useFilter();
  const id = useId();
  const makeable = names.filter(({ can_make }) => can_make);
  const isPerson = names[0].field === "assignee";

  const kind = names[0].field === "state" || names[0].field === "labels" ? names[0].field : "option";
  const offered = (name: TUnknownName) => [
    ...(name.can_make
      ? [
          {
            value: NEW,
            label: t(`pz-imports:names.new.${kind}`, {
              group: name.group ? t(`pz-statuses:groups.${name.group}`) : "",
            }),
          },
        ]
      : []),
    { value: EMPTY, label: t("pz-imports:names.leave_empty") },
    ...choices.map((choice) => ({ value: choice.id, label: choice.label })),
  ];
  const all = (names_: TUnknownName[], answer: string) =>
    onChange(Object.fromEntries(names_.map(({ value }) => [value, answer])));

  return (
    <section aria-labelledby={id} className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <div className="min-w-48 flex-1">
          <h3 id={id} className="text-body-sm-medium text-primary">
            {title}
          </h3>
          {isPerson && <p className="text-body-xs-regular text-tertiary">{t("pz-imports:names.people")}</p>}
        </div>
        {makeable.length > 1 && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("pz-imports:names.make_all")}
            onClick={() => all(makeable, NEW)}
          />
        )}
        {names.length > 1 && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("pz-imports:names.leave_all_empty")}
            onClick={() => all(names, "")}
          />
        )}
      </div>
      <ul className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle">
        {names.map((name) => {
          const answer = answerTo(options, name);
          return (
            <li key={name.value} className="flex flex-col gap-2 px-3 py-2 sm:flex-row sm:items-center sm:gap-4">
              <p className="min-w-0 flex-1 text-body-sm-regular break-words text-primary [unicode-bidi:isolate]">
                <bdi>{name.value}</bdi>{" "}
                <span className="text-body-xs-regular text-tertiary">
                  {t("pz-imports:names.rows", { count: name.rows })}
                </span>
              </p>
              <div className="sm:w-72 [&_button]:w-full">
                <ComboboxField<string, { value: string; label: string }>
                  aria-label={t("pz-imports:names.means", { name: name.value })}
                  placeholder={t("pz-imports:names.choose")}
                  size="md"
                  width="fit"
                  items={offered(name)}
                  value={answer === "" ? EMPTY : (answer ?? null)}
                  onValueChange={(next) => next && onChange({ [name.value]: next === EMPTY ? "" : next })}
                  getItemValue={({ value }) => value}
                  getItemLabel={({ label }) => label}
                  filter={({ label }, query) => contains(label, query)}
                  empty={t("common.search.no_matches_found")}
                  searchLabel={t("common.search.label")}
                />
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
