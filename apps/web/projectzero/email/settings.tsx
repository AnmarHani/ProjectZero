// SPDX-License-Identifier: AGPL-3.0-only

import { useSearchParams } from "react-router";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { emailSettingsService } from "@/projectzero/services/email-settings.service";
import { FailedEmails } from "./failed-emails";
import { NoticeRules } from "./notice-rules";
import { RelayForm } from "./relay-form";
import { TestEmail } from "./test-email";

type TView = "server" | "notices";

/** The mail server, and what goes through it. */
export function EmailSettings() {
  const { t } = useTranslation();
  const [searchParams, setSearchParams] = useSearchParams();
  const view: TView = searchParams.get("tab") === "notices" ? "notices" : "server";

  const setView = (next: TView) => {
    const params = new URLSearchParams(searchParams);
    params.set("tab", next);
    setSearchParams(params, { replace: true });
  };

  return (
    <div className="flex min-w-0 flex-col gap-8">
      <Tabs variant="underline" value={view} onValueChange={(value) => setView(value as TView)}>
        <TabsList aria-label={t("pz-email:views")}>
          <Tab value="server" label={t("pz-email:relay")} />
          <Tab value="notices" label={t("pz-email:rules.tab")} />
        </TabsList>
      </Tabs>
      {view === "server" ? <MailServer /> : <NoticeRules />}
    </div>
  );
}

function MailServer() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("pz-email-settings", emailSettingsService.load, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
  });

  if (error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("pz-email:could_not_load")}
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
          title={t("pz-email:off.title")}
          description={t("pz-email:off.about")}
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
