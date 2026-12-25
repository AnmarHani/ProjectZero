// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
import useSWR from "swr";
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
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import { displayValue } from "@/projectzero/fields/format";
import { useCurrencies } from "@/projectzero/i18n/currencies";
import { budgetService } from "@/projectzero/services/budget.service";
import type { TDepartmentRate } from "@/projectzero/services/budget.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { amountText } from "./values";

/** What an hour on the requests of a department costs, in its settings. Only for whoever manages the department. */
export function DepartmentRateSection({ department }: { department: string }) {
  const { t, currentLocale } = useTranslation();
  const { data, error, mutate } = useSWR(["pz-department-rate", department], () =>
    budgetService.departmentRate(department)
  );
  const [isOpen, setIsOpen] = useState(false);
  if (!data && !error) return null;
  const text =
    data?.amount &&
    displayValue(
      { type: "money", options: [], config: { currency: data.currency } },
      data.amount,
      currentLocale,
      "UTC"
    );
  return (
    <>
      <SettingsHeading
        variant="h6"
        title={t("pz-budget:department.title")}
        description={
          <span className="flex flex-col gap-1">
            {t("pz-budget:department.about")}
            <span className="text-body-xs-medium text-primary">
              {error ? t("pz-common:try_again") : text ? <bdi>{text}</bdi> : t("pz-budget:department.none")}
            </span>
          </span>
        }
        control={
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t(error ? "common.retry" : text ? "pz-budget:department.edit" : "pz-budget:department.set")}
            onClick={() => (error ? void mutate() : setIsOpen(true))}
          />
        }
      />
      {isOpen && data && (
        <RateDialog
          rate={data}
          onSave={async (next) => {
            await mutate(await budgetService.setDepartmentRate(department, next), { revalidate: false });
            setToast({ type: "success", title: t("pz-budget:department.saved") });
            setIsOpen(false);
          }}
          onClose={() => setIsOpen(false)}
        />
      )}
    </>
  );
}

type TDialogProps = {
  rate: TDepartmentRate;
  onSave: (rate: TDepartmentRate) => Promise<void>;
  onClose: () => void;
};

function RateDialog({ rate, onSave, onClose }: TDialogProps) {
  const { t } = useTranslation();
  const { contains } = useFilter();
  const currencies = useCurrencies();
  const [amount, setAmount] = useState(rate.amount ?? "");
  const [currency, setCurrency] = useState(rate.currency);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const save = async (value: string | null) => {
    setBusy(true);
    setProblem("");
    try {
      await onSave({ amount: value, currency });
    } catch (error) {
      setProblem((error as TPzError).message || t("pz-common:try_again"));
      setBusy(false);
    }
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (amount.trim()) void save(amount.trim());
    else setProblem(t("pz-budget:invalid_amount"));
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="sm">
        <form noValidate className="contents" onSubmit={submit}>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-budget:department.title")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <fieldset disabled={busy} className="flex min-w-0 flex-col gap-4 pb-2">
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
                <FieldInput
                  question={{
                    field_id: "department-rate",
                    type: "money",
                    label: { en: t("pz-budget:hourly"), ar: t("pz-budget:hourly") },
                    help: { en: "", ar: "" },
                    config: { currency },
                    options: [],
                    required: true,
                  }}
                  value={amount}
                  onChange={(value) => setAmount(amountText(typeof value === "string" ? value : ""))}
                />
                {problem && (
                  <p role="alert" className="text-body-sm-regular text-danger-primary">
                    {problem}
                  </p>
                )}
              </fieldset>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            {rate.amount && (
              <Button
                variant="ghost"
                size="md"
                stretch="auto"
                label={t("pz-budget:department.remove")}
                disabled={busy}
                onClick={() => void save(null)}
              />
            )}
            <Button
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
              loading={busy}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
