// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TForm } from "../types";
import { useRefusal } from "../use-forms";
import { importService, type TGoogle, type TGoogleLook } from "./service";
import { Questions } from "./sheet-check";

/** Opened at the click itself, because browsers block a window that comes later. */
const openWindow = () => window.open("", "_blank", "popup,width=560,height=720");

type Props = { busy: boolean; refused: string; onLook: (address: string) => void };

/** The address of a form at Google, once the person has signed in there. */
export function GooglePart({ busy, refused, onLook }: Props) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const { data, error, mutate } = useSWR<TGoogle, TPzError>(user && ["pz-form-google", user.id], importService.google);
  const [address, setAddress] = useState("");
  const forget = async () => {
    await importService.forget().catch(() => undefined);
    void mutate();
  };
  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h3 className="text-body-md-medium text-primary">{t("pz-questionnaires:import.google")}</h3>
        <p className="text-body-sm-regular text-secondary">
          {t(`pz-questionnaires:import.google_${data && data.state !== "ready" ? data.state : "about"}`)}
          {data?.state === "not_set_up" && data.can_set_up && ` ${t("pz-questionnaires:import.google_set_up")}`}
        </p>
      </div>
      {error && !data && (
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-questionnaires:retry")}
          onClick={() => void mutate()}
        />
      )}
      {data?.state === "signed_out" && <SignIn signedIn={() => mutate()} />}
      {data?.state === "ready" && (
        <>
          <form
            className="flex flex-wrap items-end gap-3 [&>*:first-child]:min-w-56 [&>*:first-child]:flex-1"
            onSubmit={(event) => {
              event.preventDefault();
              if (address.trim()) onLook(address.trim());
            }}
          >
            <InputField
              size="md"
              orientation="vertical"
              dir="ltr"
              label={t("pz-questionnaires:import.address")}
              placeholder="https://docs.google.com/forms/d/…/edit"
              value={address}
              error={refused || undefined}
              onChange={(event) => setAddress(event.target.value)}
            />
            <Button
              type="submit"
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-questionnaires:import.look")}
              loading={busy}
              disabled={!address.trim()}
            />
          </form>
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-body-xs-regular text-tertiary">
            {data.account && <bdi>{data.account}</bdi>}
            <button type="button" className="text-accent-primary underline" onClick={() => void forget()}>
              {t("pz-questionnaires:import.other_account")}
            </button>
          </p>
        </>
      )}
    </section>
  );
}

/** Signing in happens in a window of Google, which tells this one nothing. So the state is asked for again. */
function SignIn({ signedIn }: { signedIn: () => Promise<unknown> }) {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const [isAway, setIsAway] = useState(false);
  const go = async () => {
    const opened = openWindow();
    try {
      const { url } = await importService.signIn();
      if (!opened) return refuse({ message: t("pz-automation:connections.blocked") });
      opened.opener = null;
      opened.location.href = url;
      setIsAway(true);
    } catch (error) {
      opened?.close();
      refuse(error);
    }
    return undefined;
  };
  useEffect(() => {
    if (!isAway) return undefined;
    const ask = () => void signedIn();
    window.addEventListener("focus", ask);
    const timer = setInterval(ask, 3000);
    return () => {
      window.removeEventListener("focus", ask);
      clearInterval(timer);
    };
  }, [isAway, signedIn]);
  return (
    <div>
      <Button
        variant="secondary"
        size="md"
        stretch="auto"
        label={t("pz-questionnaires:import.sign_in")}
        onClick={() => void go()}
      />
    </div>
  );
}

type CheckProps = {
  look: TGoogleLook;
  withAnswers: boolean;
  keepsOn: boolean;
  onAnswers: (isOn: boolean) => void;
  onKeepsOn: (isOn: boolean) => void;
};

/** What becomes of a form at Google, and what does not come along. */
export function GoogleCheck({ look, withAnswers, keepsOn, onAnswers, onKeepsOn }: CheckProps) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-5">
      <p className="text-body-lg-medium break-words text-primary">
        <bdi>{look.title}</bdi>
      </p>
      <Questions questions={look.questions} />
      {look.lost.length > 0 && (
        <ul className="flex list-disc flex-col gap-1 ps-5 text-body-sm-regular text-secondary">
          {look.lost.map((what) => (
            <li key={what}>{t(`pz-questionnaires:import.lost.${what}`)}</li>
          ))}
        </ul>
      )}
      <div className="flex flex-col gap-4">
        <SwitchField
          size="md"
          switchSize="sm"
          label={t("pz-questionnaires:import.google_answers")}
          description={t("pz-questionnaires:import.closed")}
          checked={withAnswers}
          onCheckedChange={onAnswers}
        />
        {withAnswers && (
          <SwitchField
            size="md"
            switchSize="sm"
            label={t("pz-questionnaires:import.keep")}
            description={t("pz-questionnaires:import.keep_about")}
            checked={keepsOn}
            onCheckedChange={onKeepsOn}
          />
        )}
      </div>
    </div>
  );
}

/** Above the answers of a form that comes from Google: how the last look went, and the next one. */
export function GoogleLine({ form, onChange }: { form: TForm; onChange: (form: TForm) => void }) {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const [busy, setBusy] = useState<"look" | "stop" | null>(null);
  const { google } = form;
  if (!google) return null;
  const act = async (what: "look" | "stop") => {
    setBusy(what);
    try {
      onChange(await (what === "look" ? importService.lookNow(form.id) : importService.stop(form.id)));
    } catch (error) {
      refuse(error);
    }
    setBusy(null);
  };
  const { problem, checked_at: at, keeps_on: keepsOn, is_changed_here: isChanged } = google;
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-subtle bg-layer-1 px-4 py-3">
      <div className="min-w-56 flex-1">
        <p className="text-body-sm-regular text-primary">
          {at && !problem
            ? t("pz-questionnaires:import.last_look", { when: dateAndTime(at) })
            : t(`pz-questionnaires:import.${problem ? "stuck" : "coming"}`)}
        </p>
        {problem && <p className="text-body-xs-regular text-danger-primary">{problem.message}</p>}
        {!problem && isChanged && (
          <p className="text-body-xs-regular text-tertiary">{t("pz-questionnaires:import.changed_here")}</p>
        )}
      </div>
      {form.can_edit && (
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("pz-questionnaires:import.look_now")}
            loading={busy === "look"}
            disabled={!!busy}
            onClick={() => void act("look")}
          />
          {(keepsOn || problem) && (
            <Button
              variant="ghost"
              size="sm"
              stretch="auto"
              label={t("pz-questionnaires:import.stop")}
              loading={busy === "stop"}
              disabled={!!busy}
              onClick={() => void act("stop")}
            />
          )}
        </div>
      )}
    </div>
  );
}
