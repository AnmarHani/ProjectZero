// SPDX-License-Identifier: AGPL-3.0-only

import { format } from "date-fns";
import { Banner } from "@makeplane/propel/components/banner";
import { useTranslation } from "@plane/i18n";
import type { TSignInTest } from "@/orgdesk/services/signin-settings.service";

type Props = { test: TSignInTest | null; isWaiting: boolean; isOn: boolean };

/** How the last test of the saved settings went. */
export function TestResult({ test, isWaiting, isOn }: Props) {
  const { t } = useTranslation();
  if (isWaiting)
    return (
      <div role="status">
        <Banner
          variant="neutral"
          placement="inline"
          title={t("od-signin:test.waiting")}
          description={t("od-signin:test.waiting_about")}
        />
      </div>
    );
  if (!test) return null;
  const at = t("od-signin:test.at", { time: format(new Date(test.at), "PP p") });
  if (!test.ok)
    return (
      <div role="status">
        <Banner variant="danger" placement="inline" title={test.explanation ?? ""} description={at} />
      </div>
    );
  return (
    <div role="status">
      <Banner
        variant="info"
        placement="inline"
        title={t(isOn ? "od-signin:test.passed" : "od-signin:test.passed_switch_on")}
        description={at}
      />
    </div>
  );
}
