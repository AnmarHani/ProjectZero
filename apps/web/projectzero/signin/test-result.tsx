// SPDX-License-Identifier: AGPL-3.0-only

import { Banner } from "@makeplane/propel/components/banner";
import { useTranslation } from "@plane/i18n";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TSignInTest } from "@/projectzero/services/signin-settings.service";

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
          title={t("pz-signin:test.waiting")}
          description={t("pz-signin:test.waiting_about")}
        />
      </div>
    );
  if (!test) return null;
  const at = t("pz-signin:test.at", { time: dateAndTime(test.at) });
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
        title={t(isOn ? "pz-signin:test.passed" : "pz-signin:test.passed_switch_on")}
        description={at}
      />
    </div>
  );
}
