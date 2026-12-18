// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
import { observer } from "mobx-react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { SettingsHeading } from "@/components/settings/heading";
import { useUser } from "@/hooks/store/user";
import { meetingSettingsService } from "@/orgdesk/services/meetings-settings.service";
import type { TCalendlyTest, TMeetingSettings } from "@/orgdesk/services/meetings-settings.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { dayText, momentText } from "../times";

type Props = {
  settings: TMeetingSettings;
  /** What the server answered after a change. */
  onSaved: (settings: TMeetingSettings) => void;
  /** After a change whose answer does not say how the page stands now. */
  onReload: () => void;
};

/** The longest token the server takes (`items/views/calendly.py`). */
const LONGEST_TOKEN = 4000;
/** The name of the other product, the same in both languages. */
const CALENDLY = "Calendly";

/** Connecting Calendly with a personal access token, testing it, replacing it and disconnecting (FR-33.6 to FR-33.9). */
export const CalendlyConnection = observer(function CalendlyConnection({ settings, onSaved, onReload }: Props) {
  const { t, currentLocale } = useTranslation();
  const { product_name } = useBrand();
  const { data: user } = useUser();
  const zone = user?.user_timezone || "UTC";
  const { calendly, interval_minutes: minutes } = settings;
  const isSet = calendly.token_set;

  const [token, setToken] = useState("");
  const [isConnecting, setIsConnecting] = useState(false);
  const [refusal, setRefusal] = useState("");
  const [test, setTest] = useState<TCalendlyTest | null>(null);
  const [isTesting, setIsTesting] = useState(false);
  const [isAsking, setIsAsking] = useState(false);
  const [isDisconnecting, setIsDisconnecting] = useState(false);

  const when = (time: string) => momentText(time, currentLocale, zone);

  const connect = async (event: FormEvent) => {
    event.preventDefault();
    const typed = token.trim();
    if (!typed) return;
    setIsConnecting(true);
    setRefusal("");
    setTest(null);
    try {
      onSaved(await meetingSettingsService.connect(typed));
      setToken("");
    } catch (error) {
      setRefusal((error as TOdError).message || t("od-settings:try_again"));
    } finally {
      setIsConnecting(false);
    }
  };

  const runTest = async () => {
    setIsTesting(true);
    setRefusal("");
    try {
      setTest(await meetingSettingsService.test());
    } catch (error) {
      setTest(null);
      setRefusal((error as TOdError).message || t("od-settings:try_again"));
    } finally {
      setIsTesting(false);
    }
  };

  const disconnect = async () => {
    setIsDisconnecting(true);
    try {
      await meetingSettingsService.disconnect();
      setIsAsking(false);
      setTest(null);
      setRefusal("");
      setToast({ type: "success", title: t("od-meetings:settings.disconnected") });
      onReload();
    } catch (error) {
      setToast({ type: "error", title: (error as TOdError).message || t("od-settings:try_again") });
    } finally {
      setIsDisconnecting(false);
    }
  };

  return (
    <section className="flex flex-col gap-6">
      <SettingsHeading
        variant="h6"
        title={CALENDLY}
        description={
          isSet && calendly.connected_at
            ? t("od-meetings:settings.connected", {
                name: `\u2068${calendly.account}\u2069`,
                date: dayText(calendly.connected_at, currentLocale, zone),
              })
            : t("od-meetings:settings.not_connected")
        }
        control={
          isSet && (
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("od-meetings:settings.test")}
                loading={isTesting}
                onClick={() => void runTest()}
              />
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("od-meetings:settings.disconnect")}
                onClick={() => setIsAsking(true)}
              />
            </div>
          )
        }
      />
      {!isSet && (
        <p className="text-body-sm-regular text-secondary">
          {t("od-meetings:settings.before", { product: product_name, minutes })}
        </p>
      )}
      <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => void connect(event)} noValidate>
        <div className="min-w-0 flex-1 basis-72">
          <InputField
            size="lg"
            orientation="vertical"
            type="password"
            dir="ltr"
            autoComplete="off"
            spellCheck={false}
            maxLength={LONGEST_TOKEN}
            label={t("od-meetings:settings.token")}
            description={t(isSet ? "od-meetings:settings.token_saved" : "od-meetings:settings.token_help")}
            placeholder={isSet ? "••••••••" : undefined}
            value={token}
            onChange={(event) => {
              setToken(event.target.value);
              setRefusal("");
            }}
          />
        </div>
        <Button
          type="submit"
          variant={isSet ? "secondary" : "primary"}
          size="lg"
          stretch="auto"
          label={t(isSet ? "od-meetings:settings.replace" : "od-meetings:settings.connect")}
          loading={isConnecting}
          disabled={!token.trim()}
        />
      </form>
      {isConnecting && (
        <p role="status" className="text-body-xs-regular text-tertiary">
          {t("od-meetings:settings.checking")}
        </p>
      )}
      {refusal && <Banner variant="danger" placement="inline" title={refusal} />}
      {!isTesting && test && (
        <Banner
          variant={test.ok ? "info" : "danger"}
          placement="inline"
          title={test.explanation}
          description={t("od-meetings:settings.tested_at", { time: when(test.at) })}
        />
      )}
      {isSet && <ReadingStatus settings={settings} onReload={onReload} />}
      <ConfirmDialog
        isOpen={isAsking}
        isSubmitting={isDisconnecting}
        title={t("od-meetings:settings.disconnect_dialog.title")}
        content={t("od-meetings:settings.disconnect_dialog.text")}
        primaryButtonText={{
          default: t("od-meetings:settings.disconnect"),
          loading: t("od-meetings:settings.disconnecting"),
        }}
        handleClose={() => setIsAsking(false)}
        handleSubmit={disconnect}
      />
    </section>
  );
});

/** When Calendly was last read and how it went, with "Read now". */
const ReadingStatus = observer(function ReadingStatus({ settings, onReload }: Omit<Props, "onSaved">) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const zone = user?.user_timezone || "UTC";
  const [isReading, setIsReading] = useState(false);
  const { state, status, following: count } = settings.calendly;
  const when = (time: string) => momentText(time, currentLocale, zone);

  const readNow = async () => {
    setIsReading(true);
    try {
      await meetingSettingsService.readNow();
      setToast({ type: "success", title: t("od-meetings:settings.reading_now") });
      onReload();
    } catch (error) {
      const { code, message } = error as TOdError;
      setToast({ type: code === "too_soon" ? "info" : "error", title: message || t("od-settings:try_again") });
    } finally {
      setIsReading(false);
    }
  };

  let text: string;
  if (state === "unreadable") text = t("od-meetings:settings.status.unreadable");
  else if (state === "refused")
    text = t("od-meetings:settings.status.refused", { time: when(status.last_try_at ?? "") });
  else if (state === "failing" && status.failing_since)
    text = t("od-meetings:settings.status.failing", {
      time: when(status.failing_since),
      next: when(
        new Date(
          Date.parse(status.last_try_at ?? status.failing_since) + settings.interval_minutes * 60_000
        ).toISOString()
      ),
    });
  else if (status.last_ok_at) text = t("od-meetings:settings.status.ok", { time: when(status.last_ok_at), count });
  else text = t("od-meetings:settings.status.not_read", { count });

  const isBad = state === "refused" || state === "unreadable";
  return (
    <Banner
      variant={isBad ? "danger" : state === "failing" ? "warning" : "info"}
      placement="inline"
      title={text}
      actions={
        !isBad && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("od-meetings:settings.read_now")}
            loading={isReading}
            onClick={() => void readNow()}
          />
        )
      }
    />
  );
});
