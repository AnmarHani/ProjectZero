// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import useSWR from "swr";
import { HideOutline, ShowOutline } from "@makeplane/propel/icons";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { PasswordStrengthIndicator } from "@plane/blocks/auth";
import { BrandLogo } from "@plane/blocks/icons";
import { E_PASSWORD_STRENGTH } from "@plane/constants";
import { LANGUAGE_STORAGE_KEY, SUPPORTED_LANGUAGES, useTranslation } from "@plane/i18n";
import type { TLanguage } from "@plane/i18n";
import { getPasswordStrength, useBrand } from "@plane/utils";
import { LogoSpinner } from "@/components/common/logo-spinner";
import { PageHead } from "@/components/core/page-title";
import { TimezoneSelect } from "@/components/global/timezone-select";
import { DEFAULT_COLOUR, WHITE, readableInk } from "@/projectzero/brand/ink";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { setupService } from "@/projectzero/services/setup.service";
import { formatCode, isWholeCode } from "./code";
import { NamedAppPicture, TerminalPicture } from "./first-pictures";

const STEPS = ["code", "names", "account"] as const;
type TStep = (typeof STEPS)[number];
/** Browsers still call some places by the name they had before. */
const OLD_ZONES: Record<string, string> = {
  "Asia/Calcutta": "Asia/Kolkata",
  "Asia/Saigon": "Asia/Ho_Chi_Minh",
  "Asia/Katmandu": "Asia/Kathmandu",
  "Asia/Rangoon": "Asia/Yangon",
  "Europe/Kiev": "Europe/Kyiv",
  "America/Buenos_Aires": "America/Argentina/Buenos_Aires",
};
const zoneOfBrowser = () => {
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  return OLD_ZONES[zone] ?? zone;
};
const isEmail = (text: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text.trim());

/** What a visitor of a server without people sees at every address: how its first person comes in. */
export function FirstSetup() {
  const { t } = useTranslation();
  const { data: isNeeded, error, mutate } = useSWR("pz-setup", setupService.isNeeded, { revalidateOnFocus: false });

  if (error)
    return <Said text={t("pz-setup:first.could_not_load")} action={t("common.retry")} onAction={() => void mutate()} />;
  if (isNeeded === undefined)
    return (
      <div className="grid h-screen w-full place-items-center">
        <LogoSpinner />
      </div>
    );
  if (!isNeeded)
    return (
      <Said
        text={t("pz-setup:first.done")}
        action={t("pz-shell:auth.sign_in")}
        onAction={() => window.location.assign("/")}
      />
    );
  return <Steps />;
}

const Said = ({ text, action, onAction }: { text: string; action: string; onAction: () => void }) => (
  <div className="grid h-screen w-full place-items-center p-8">
    <div className="flex max-w-md flex-col items-center gap-5 text-center">
      <p className="text-h5-medium text-primary" role="status">
        {text}
      </p>
      <Button variant="primary" size="lg" stretch="auto" label={action} onClick={onAction} />
    </div>
  </div>
);

function Steps() {
  const { t, currentLocale, changeLanguage } = useTranslation();
  const brand = useBrand();
  const [step, setStep] = useState<TStep>("code");
  const [code, setCode] = useState("");
  const [values, setValues] = useState({ organization: "", first_name: "", last_name: "", email: "", password: "" });
  const [timezone, setTimezone] = useState(zoneOfBrowser);
  const [isShown, setIsShown] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [problems, setProblems] = useState<Record<string, string>>({});

  // Until somebody chooses, the page speaks the language of the browser.
  useEffect(() => {
    if (!localStorage.getItem(LANGUAGE_STORAGE_KEY) && navigator.language.startsWith("ar")) changeLanguage("ar");
  }, [changeLanguage]);

  const change = (key: keyof typeof values) => (event: { target: { value: string } }) => {
    setValues({ ...values, [key]: event.target.value });
    setProblems({});
  };

  const refused = ({ code: reason, details }: TPzError) => {
    const minutes = Number(details.minutes ?? 1);
    if (reason === "setup_code_wrong" || reason === "setup_locked") {
      setStep("code");
      setProblems({
        code: reason === "setup_locked" ? t("pz-setup:first.locked", { minutes }) : t("pz-setup:first.wrong_code"),
      });
    } else if (reason === "has_account") setProblems({ email: t("pz-setup:first.has_account") });
    else if (reason === "invalid") {
      const fields = Object.keys((details.fields as object | undefined) ?? {});
      setProblems({
        ...(fields.includes("email") && { email: t("pz-setup:first.needed.email") }),
        ...(fields.includes("password") && { password: t("pz-setup:first.needed.password") }),
        ...(fields.includes("timezone") && { timezone: t("pz-setup:first.needed.timezone") }),
        ...(!fields.some((field) => ["email", "password", "timezone"].includes(field)) && {
          all: t("pz-settings:try_again"),
        }),
      });
    } else if (reason === "not_found") window.location.assign("/");
    else setProblems({ all: t(reason === "network" ? "pz-setup:first.no_answer" : "pz-setup:first.too_fast") });
  };

  /** What is missing on this screen, or nothing. */
  const missing = (): Record<string, string> => {
    if (step === "code") return isWholeCode(code) ? {} : { code: t("pz-setup:first.needed.code") };
    if (step === "names")
      return {
        ...(!values.organization.trim() && { organization: t("pz-setup:first.needed.organization") }),
        ...(!values.first_name.trim() && { first_name: t("pz-setup:first.needed.first_name") }),
      };
    return {
      ...(!isEmail(values.email) && { email: t("pz-setup:first.needed.email") }),
      ...(getPasswordStrength(values.password) !== E_PASSWORD_STRENGTH.STRENGTH_VALID && {
        password: t("pz-setup:first.needed.password"),
      }),
    };
  };

  const next = async (event: FormEvent) => {
    event.preventDefault();
    const found = missing();
    setProblems(found);
    if (Object.keys(found).length > 0) return;
    if (step === "names") return setStep("account");
    setIsBusy(true);
    try {
      if (step === "code") {
        await setupService.checkCode(code);
        setStep("names");
      } else {
        const { slug } = await setupService.found(code, { ...values, language: currentLocale, timezone });
        // A new start, because everything the app knows about this server is different now.
        return window.location.assign(`/${slug}/setup/`);
      }
    } catch (error) {
      refused(error as TPzError);
    }
    setIsBusy(false);
  };

  const colour = brand.primary_color ?? DEFAULT_COLOUR;
  const ink = readableInk(colour);
  const password = values.password;

  return (
    <div className="flex min-h-screen w-full flex-col bg-surface-1 md:h-screen md:flex-row">
      <PageHead title={t("pz-setup:first.title")} />
      <div
        className="flex shrink-0 flex-col gap-8 px-6 py-6 md:h-full md:w-1/2 md:p-10"
        style={{ backgroundColor: colour, color: ink }}
      >
        <BrandLogo ground={ink === WHITE ? "dark" : "light"} onColour={colour} height={32} />
        <div className={`${step === "account" ? "hidden md:flex" : "flex"} flex-1 items-center justify-center`}>
          {step === "code" ? (
            <TerminalPicture code={code} />
          ) : (
            <NamedAppPicture organization={values.organization} first={values.first_name} last={values.last_name} />
          )}
        </div>
      </div>

      <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-6 py-6 md:p-10">
        <div className="self-end">
          <Tabs variant="contained" value={currentLocale} onValueChange={(chosen: TLanguage) => changeLanguage(chosen)}>
            <TabsList aria-label={t("language")}>
              {SUPPORTED_LANGUAGES.map(({ value, label }) => (
                <Tab key={value} value={value} label={label} />
              ))}
            </TabsList>
          </Tabs>
        </div>
        <form
          key={step}
          className="pz-next m-auto flex w-full max-w-md flex-col gap-6 py-8"
          onSubmit={(event) => void next(event)}
          noValidate
        >
          <div className="flex flex-col gap-2">
            <h1 className="text-h2-semibold text-primary">
              {t(`pz-setup:first.${step}.title`, { product: brand.product_name })}
            </h1>
            <p className="text-body-md-regular text-secondary">{t(`pz-setup:first.${step}.about`)}</p>
          </div>
          {problems.all && <Banner role="alert" placement="inline" variant="danger" title={problems.all} />}

          {step === "code" && (
            <InputField
              size="2xl"
              orientation="vertical"
              label={t("pz-setup:first.code.label")}
              hint={t("pz-setup:first.code.hint")}
              value={code}
              onChange={(event) => {
                setCode(formatCode(event.target.value));
                setProblems({});
              }}
              placeholder="ABCD-EFGH-JKLM"
              error={problems.code}
              dir="ltr"
              autoComplete="one-time-code"
              autoCapitalize="characters"
              spellCheck={false}
              // oxlint-disable-next-line jsx_a11y/no-autofocus
              autoFocus
            />
          )}

          {step === "names" && (
            <>
              <InputField
                size="xl"
                orientation="vertical"
                label={t("pz-setup:first.names.organization")}
                placeholder={t("pz-setup:first.organization_example")}
                value={values.organization}
                onChange={change("organization")}
                error={problems.organization}
                autoComplete="organization"
                maxLength={80}
                // oxlint-disable-next-line jsx_a11y/no-autofocus
                autoFocus
              />
              <div className="grid gap-4 sm:grid-cols-2">
                <InputField
                  size="xl"
                  orientation="vertical"
                  label={t("pz-setup:first.names.first_name")}
                  value={values.first_name}
                  onChange={change("first_name")}
                  error={problems.first_name}
                  autoComplete="given-name"
                  maxLength={100}
                />
                <InputField
                  size="xl"
                  orientation="vertical"
                  label={t("pz-setup:first.names.last_name")}
                  value={values.last_name}
                  onChange={change("last_name")}
                  autoComplete="family-name"
                  maxLength={100}
                />
              </div>
            </>
          )}

          {step === "account" && (
            <>
              <InputField
                size="xl"
                orientation="vertical"
                type="email"
                label={t("pz-setup:first.account.email")}
                placeholder="name@example.com"
                value={values.email}
                onChange={change("email")}
                error={problems.email}
                autoComplete="username"
                // oxlint-disable-next-line jsx_a11y/no-autofocus
                autoFocus
              />
              <div className="flex flex-col gap-2">
                <InputField
                  size="xl"
                  orientation="vertical"
                  type={isShown ? "text" : "password"}
                  label={t("auth.common.password.set_password")}
                  value={password}
                  onChange={change("password")}
                  error={problems.password}
                  autoComplete="new-password"
                  maxLength={128}
                  endIcon={
                    <button
                      type="button"
                      onClick={() => setIsShown(!isShown)}
                      className="grid size-5 shrink-0 place-items-center"
                      aria-label={t(`aria_labels.auth_forms.${isShown ? "hide" : "show"}_password`)}
                    >
                      {isShown ? (
                        <HideOutline className="size-5 text-placeholder" />
                      ) : (
                        <ShowOutline className="size-5 text-placeholder" />
                      )}
                    </button>
                  }
                />
                {password && getPasswordStrength(password) !== E_PASSWORD_STRENGTH.STRENGTH_VALID && (
                  <PasswordStrengthIndicator password={password} isFocused />
                )}
              </div>
              <TimezoneSelect
                value={timezone}
                onChange={(zone) => {
                  setTimezone(zone);
                  setProblems({});
                }}
                errorMessage={problems.timezone}
                fieldLabel={t("pz-setup:first.account.timezone")}
                label={t("pz-setup:first.account.timezone")}
              />
            </>
          )}

          <div className="flex items-center gap-3">
            {step !== "code" && (
              <Button
                variant="secondary"
                size="lg"
                stretch="auto"
                label={t("pz-setup:back")}
                onClick={() => {
                  setProblems({});
                  setStep(step === "account" ? "names" : "code");
                }}
              />
            )}
            <div className="min-w-0 flex-1">
              <Button
                type="submit"
                variant="primary"
                size="lg"
                stretch="full"
                label={step === "account" ? t("pz-setup:first.finish") : t("common.continue")}
                loading={isBusy}
              />
            </div>
          </div>
          <StepDots at={STEPS.indexOf(step)} of={STEPS.length} />
        </form>
      </div>
    </div>
  );
}

const StepDots = ({ at, of }: { at: number; of: number }): ReactNode => {
  const { t } = useTranslation();
  return (
    <div role="img" aria-label={t("pz-setup:step_of", { step: at + 1, all: of })} className="flex justify-center gap-2">
      {Array.from({ length: of }, (_, dot) => (
        <span
          key={dot}
          className={`h-2 rounded-full transition-all ${dot === at ? "w-6 bg-accent-primary" : "w-2 bg-layer-3"}`}
        />
      ))}
    </div>
  );
};
