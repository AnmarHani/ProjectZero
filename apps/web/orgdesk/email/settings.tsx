// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { emailSettingsService } from "@/orgdesk/services/email-settings.service";
import { FailedEmails } from "./failed-emails";
import { RelayForm } from "./relay-form";
import { TestEmail } from "./test-email";

/** The mail server that sends the app's emails. */
export function EmailSettings() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("od-email-settings", emailSettingsService.load, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
  });

  if (error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("od-email:could_not_load")}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
      />
    );
  if (!data)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="48px" width="100%" />
        <Loader.Item height="240px" width="100%" />
      </Loader>
    );

  const { host, port, security, username, from_address, password_set } = data;
  return (
    <div className="flex flex-col gap-10">
      {!data.enabled && (
        <Banner
          variant="info"
          placement="inline"
          title={t("od-email:off.title")}
          description={t("od-email:off.about")}
        />
      )}
      <RelayForm
        key={JSON.stringify([host, port, security, username, from_address, password_set])}
        saved={data}
        onSave={(relay) => mutate(emailSettingsService.save(relay), { revalidate: false })}
      />
      {data.enabled && (
        <TestEmail lastReport={data.last_test} onReport={(last_test) => void mutate({ ...data, last_test }, false)} />
      )}
      <FailedEmails />
    </div>
  );
}
