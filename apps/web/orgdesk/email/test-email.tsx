// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
import { format } from "date-fns";
import { observer } from "mobx-react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { useUser } from "@/hooks/store/user";
import { emailSettingsService } from "@/orgdesk/services/email-settings.service";
import type { TEmailReport } from "@/orgdesk/services/email-settings.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";

type Props = { lastReport: TEmailReport | null; onReport: (report: TEmailReport) => void };

/** Sends one email through the saved settings. The result stays on the page while the settings are being fixed. */
export const TestEmail = observer(function TestEmail({ lastReport, onReport }: Props) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const [to, setTo] = useState(user?.email ?? "");
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState("");

  const send = async (event: FormEvent) => {
    event.preventDefault();
    setIsSending(true);
    setProblem("");
    try {
      onReport(await emailSettingsService.test(to));
    } catch (refusal) {
      const { details, message } = refusal as TOdError;
      setProblem(details?.fields ? t("od-email:from_address_refused") : message || t("od-settings:try_again"));
    } finally {
      setIsSending(false);
    }
  };

  return (
    <form className="flex flex-col gap-4" onSubmit={(event) => void send(event)} noValidate>
      <SettingsHeading variant="h6" title={t("od-email:test.title")} description={t("od-email:test.about")} />
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-0 flex-1 basis-72">
          <InputField
            size="lg"
            orientation="vertical"
            type="email"
            dir="ltr"
            label={t("od-email:test.to")}
            value={to}
            onChange={(event) => setTo(event.target.value.trim())}
          />
        </div>
        <Button
          type="submit"
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t("od-email:test.send")}
          loading={isSending}
          disabled={!to}
        />
      </div>
      {problem && <Banner variant="danger" placement="inline" title={problem} />}
      {!isSending && !problem && lastReport && (
        <Banner
          variant={lastReport.ok ? "info" : "danger"}
          placement="inline"
          title={lastReport.explanation ?? t("od-email:test.sent", { to: lastReport.to })}
          description={
            <span className="flex flex-col gap-1">
              {lastReport.ok && <span>{t("od-email:test.sent_about")}</span>}
              {lastReport.relay_reply && (
                <span>
                  {t("od-email:test.reply")} <bdi className="font-code break-words">{lastReport.relay_reply}</bdi>
                </span>
              )}
              <span>{t("od-email:test.at", { time: format(new Date(lastReport.at), "PP p") })}</span>
            </span>
          }
        />
      )}
    </form>
  );
});
