// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { InputField } from "@makeplane/propel/components/input-field";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { AI_LIMITS, aiSettingsService } from "@/projectzero/services/ai-settings.service";
import type { TAiAdvice, TAiLimit, TAiSettings } from "@/projectzero/services/ai-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

const prefix = "pz-ai-settings:limits.";

/** The same numbers as in the API. */
const RANGES: Record<TAiLimit, readonly [number, number]> = {
  per_person_hourly: [1, 1000],
  organization_daily: [1, 100_000],
  parallel: [1, 100],
  context_tokens: [1024, 2_000_000],
  first_word_seconds: [10, 600],
};
const CAN_BE_UNLIMITED = new Set<TAiLimit>(["per_person_hourly", "organization_daily"]);

/** How often AI may be used and what the AI server can take, with what we recommend and why. */
export function LimitsView() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("pz-ai-limits", aiSettingsService.load, { revalidateOnFocus: false });
  const body = () => {
    if (error && !data) return <CouldNotLoad title={t(prefix + "load_failed")} retry={mutate} />;
    if (!data)
      return (
        <Loader>
          <Loader.Item height="320px" width="100%" />
        </Loader>
      );
    return (
      <>
        <LimitsForm
          key={AI_LIMITS.map((name) => data[name]).join()}
          settings={data}
          saved={(settings) => void mutate(settings, { revalidate: false })}
        />
        <Memory memory={data.memory} />
      </>
    );
  };
  return (
    <section className="flex min-w-0 flex-col gap-6">
      <SettingsHeading variant="h6" title={t(prefix + "title")} description={t(prefix + "about")} />
      {body()}
    </section>
  );
}

/** What is typed for a limit. The number stays while the limit is switched off. */
type TTyped = { text: string; isUnlimited: boolean };

const typedOf = (value: number): TTyped => ({ text: value ? String(value) : "", isUnlimited: value === 0 });

/** The number to save, or undefined when it is none that the server takes. */
function valueOf(name: TAiLimit, { text, isUnlimited }: TTyped) {
  if (isUnlimited) return 0;
  const [least, most] = RANGES[name];
  const value = /^\d+$/.test(text.trim()) ? Number(text) : NaN;
  return value >= least && value <= most ? value : undefined;
}

function LimitsForm({ settings, saved }: { settings: TAiSettings; saved: (settings: TAiSettings) => void }) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState<Partial<Record<TAiLimit, TTyped>>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");
  const typedIn = (name: TAiLimit) => typed[name] ?? typedOf(settings[name]);
  const changed = AI_LIMITS.filter((name) => valueOf(name, typedIn(name)) !== settings[name]);
  const isValid = changed.every((name) => valueOf(name, typedIn(name)) !== undefined);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    setProblem("");
    try {
      const kept = await aiSettingsService.save(
        Object.fromEntries(changed.map((name) => [name, valueOf(name, typedIn(name))]))
      );
      setToast({ type: "success", title: t(prefix + "saved") });
      saved(kept);
    } catch (refusal) {
      setProblem((refusal as Partial<TPzError>).message || t("pz-settings:try_again"));
    } finally {
      setIsSaving(false);
    }
  };

  const usedToday = settings.organization_daily
    ? t(prefix + "used_of", { used: settings.organization_used, limit: settings.organization_daily })
    : t(prefix + "used", { used: settings.organization_used });

  return (
    <form className="flex max-w-xl flex-col gap-6" onSubmit={(event) => void save(event)} noValidate>
      {AI_LIMITS.map((name) => (
        <LimitField
          key={name}
          name={name}
          typed={typedIn(name)}
          onChange={(next) => {
            setTyped({ ...typed, [name]: next });
            setProblem("");
          }}
          advice={settings.recommended[name]}
          hint={name === "organization_daily" ? usedToday : undefined}
        />
      ))}
      {problem && <Banner variant="danger" placement="inline" title={problem} />}
      <div>
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={t(prefix + "save")}
          loading={isSaving}
          disabled={!changed.length || !isValid}
        />
      </div>
    </form>
  );
}

type FieldProps = {
  name: TAiLimit;
  typed: TTyped;
  onChange: (typed: TTyped) => void;
  advice: TAiAdvice | undefined;
  hint: string | undefined;
};

function LimitField({ name, typed, onChange, advice, hint }: FieldProps) {
  const { t } = useTranslation();
  const value = valueOf(name, typed);
  const [least, most] = RANGES[name];
  const label = t(`pz-ai-settings:${name}`);
  return (
    <div role="group" aria-label={label} className="flex flex-col gap-2">
      <InputField
        size="lg"
        orientation="vertical"
        inputMode="numeric"
        dir="ltr"
        label={label}
        description={t(`pz-ai-settings:${name}_about`)}
        hint={hint}
        error={value === undefined ? t("pz-ai-settings:range", { least, most }) : undefined}
        value={typed.isUnlimited ? "" : typed.text}
        disabled={typed.isUnlimited}
        onChange={(event) => onChange({ ...typed, text: event.target.value })}
      />
      {CAN_BE_UNLIMITED.has(name) && (
        <CheckboxField
          size="md"
          label={t(prefix + "unlimited")}
          checked={typed.isUnlimited}
          onCheckedChange={(isUnlimited) => onChange({ ...typed, isUnlimited })}
        />
      )}
      {advice && (
        <div className="flex flex-wrap items-center gap-3 rounded-md bg-layer-1 p-3">
          <p className="min-w-0 flex-1 basis-60 text-caption-md-regular text-secondary">
            {t(`${prefix}reason.${advice.reason}`, advice)}
          </p>
          {advice.value !== null && advice.value !== value && (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              stretch="auto"
              label={advice.value ? t(prefix + "use", { value: advice.value }) : t(prefix + "use_unlimited")}
              onClick={() => onChange(typedOf(advice.value ?? 0))}
            />
          )}
        </div>
      )}
    </div>
  );
}

/** Only to read: what the machine has and what the container may take of it. */
function Memory({ memory: { machine, container } }: { memory: TAiSettings["memory"] }) {
  const { t, currentLocale } = useTranslation();
  if (machine === null && container === null) return null;
  const size = (bytes: number) =>
    new Intl.NumberFormat(currentLocale, { maximumFractionDigits: 1, numberingSystem: "latn" }).format(
      bytes / 1024 ** 3
    );
  return (
    <div className="flex max-w-xl flex-col gap-1 text-caption-md-regular text-secondary">
      <h3 className="text-body-sm-semibold text-primary">{t(prefix + "memory.title")}</h3>
      {machine !== null && <p>{t(prefix + "memory.machine", { size: size(machine) })}</p>}
      {container !== null && (
        <p>
          {container
            ? t(prefix + "memory.container", { size: size(container) })
            : t(prefix + "memory.container_unlimited")}
        </p>
      )}
      <p>{t(prefix + "memory.about")}</p>
    </div>
  );
}
