// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useFilter } from "@makeplane/propel/components/combobox";
import { ComboboxField } from "@makeplane/propel/components/combobox-field";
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
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import { displayValue } from "@/projectzero/fields/format";
import { useCurrencies } from "@/projectzero/i18n/currencies";
import { isolated } from "@/projectzero/i18n/label";
import type { TBudgetChange, TProjectBudget } from "@/projectzero/services/budget.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { amountText, changeFor, fixedCurrency, latestRate, suggestedStart } from "./values";
import type { TEdit } from "./values";

type Props = {
  budget: TProjectBudget;
  edit: TEdit;
  onClose: () => void;
  onSave: (change: TBudgetChange) => Promise<void>;
};

const field = (type: "money" | "date", label: string, currency?: string): TFormQuestion => ({
  type,
  field_id: "budget-" + type,
  label: { en: label, ar: label },
  help: { en: "", ar: "" },
  config: currency ? { currency } : {},
  options: [],
  required: true,
});

export function BudgetEditor({ budget, edit, onClose, onSave }: Props) {
  const { t, currentLocale } = useTranslation();
  const { contains } = useFilter();
  const currencies = useCurrencies();
  const saving = useRef(false);
  const noteId = useId();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [currency, setCurrency] = useState(budget.currency);
  const [amount, setAmount] = useState((edit.kind === "budget" ? budget.amount : edit.entry?.amount) ?? "");
  const [person, setPerson] = useState(edit.kind === "rate" ? (edit.entry?.user_id ?? "") : "");
  const [day, setDay] = useState(
    (edit.kind === "expense"
      ? edit.entry?.spent_on
      : edit.kind === "rate" && edit.entry
        ? edit.entry.starts_on
        : null) ?? budget.today
  );
  const [note, setNote] = useState(edit.kind === "expense" ? (edit.entry?.note ?? "") : "");
  const title =
    edit.kind === "budget" ? (budget.amount === null ? "set" : "edit") : `${edit.entry ? "edit" : "add"}_${edit.kind}`;
  const last = latestRate(budget, person);
  const date = (text: string) =>
    isolated(displayValue({ type: "date", options: [], config: {} }, text, currentLocale, "UTC"));

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (saving.current) return;
    const change = changeFor(budget, edit, { currency, amount, day, person, note });
    if (typeof change === "string") return setFailure(t(`pz-budget:${change}`));
    saving.current = true;
    setBusy(true);
    setFailure("");
    try {
      await onSave(change);
    } catch (error) {
      setFailure((error as TPzError).message || t("pz-common:try_again"));
    } finally {
      saving.current = false;
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="sm">
        <form noValidate className="contents" onSubmit={(event) => void submit(event)} onChange={() => setFailure("")}>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t(`pz-budget:${title}`)}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <fieldset disabled={busy} className="flex min-w-0 flex-col gap-4 pb-2">
                {edit.kind === "budget" &&
                  (fixedCurrency(budget) ? (
                    <p className="text-body-xs-regular text-secondary">{t("pz-budget:currency_locked")}</p>
                  ) : (
                    <ComboboxField<string, (typeof currencies)[number]>
                      label={t("pz-budget:currency")}
                      aria-label={t("pz-budget:currency")}
                      size="lg"
                      items={currencies}
                      value={currency}
                      onValueChange={(next) => next && setCurrency(next)}
                      getItemValue={({ code }) => code}
                      getItemLabel={({ label }) => label}
                      filter={({ label }, query) => contains(label, query)}
                      empty={t("common.search.no_matches_found")}
                      searchLabel={t("common.search.label")}
                    />
                  ))}
                {edit.kind === "rate" &&
                  (edit.entry ? (
                    <p className="text-body-sm-regular text-secondary">
                      <bdi>{edit.entry.display_name}</bdi> · {t("pz-budget:from", { day: date(edit.entry.starts_on) })}
                    </p>
                  ) : (
                    <ComboboxField<string, TProjectBudget["people"][number]>
                      label={t("pz-budget:person")}
                      aria-label={t("pz-budget:person")}
                      size="lg"
                      required
                      items={budget.people}
                      value={person || null}
                      placeholder={t("pz-forms:choose")}
                      onValueChange={(next) => {
                        setPerson(next ?? "");
                        setDay(suggestedStart(budget, next ?? ""));
                        setFailure("");
                      }}
                      getItemValue={({ id }) => id}
                      getItemLabel={({ display_name }) => display_name}
                      filter={({ display_name }, query) => contains(display_name, query)}
                      empty={t("common.search.no_matches_found")}
                      searchLabel={t("common.search.label")}
                    />
                  ))}
                <FieldInput
                  question={field("money", t(edit.kind === "rate" ? "pz-budget:hourly" : "pz-budget:amount"), currency)}
                  value={amount}
                  onChange={(value) => setAmount(amountText(typeof value === "string" ? value : ""))}
                />
                {(edit.kind === "expense" || (edit.kind === "rate" && !edit.entry)) && (
                  <FieldInput
                    question={field("date", t(edit.kind === "rate" ? "pz-budget:starts" : "pz-budget:day"))}
                    value={day}
                    onChange={(value) => {
                      setDay(typeof value === "string" ? value : "");
                      setFailure("");
                    }}
                    disabled={busy}
                  />
                )}
                {edit.kind === "rate" && !edit.entry && (
                  <p className="text-body-xs-regular text-secondary">
                    {last ? t("pz-budget:next_rate", { day: date(last) }) : t("pz-budget:first_rate")}
                  </p>
                )}
                {edit.kind === "expense" && (
                  <TextAreaField
                    id={noteId}
                    size="lg"
                    rows={2}
                    maxLength={500}
                    label={t("pz-budget:note")}
                    dir={note ? "auto" : undefined}
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                  />
                )}
                {failure && (
                  <p role="alert" className="text-body-sm-regular text-danger-primary">
                    {failure}
                  </p>
                )}
              </fieldset>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              type="button"
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("cancel")}
              disabled={busy}
              onClick={onClose}
            />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-budget:save")}
              disabled={busy}
              loading={busy}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
