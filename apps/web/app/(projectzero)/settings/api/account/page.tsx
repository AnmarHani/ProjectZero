// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { tokensService } from "@/projectzero/services/tokens.service";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";
import { ServiceAccount } from "@/projectzero/tokens/service-account";
import type { TServiceAccountDetail } from "@/projectzero/tokens/types";
import type { Route } from "./+types/page";

const CLOSED = new Set(["not_found", "forbidden"]);

/** One service account. Who does not manage them finds none here, as if there were none. */
export default function ServiceAccountPage({ params: { accountId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR<TServiceAccountDetail, TPzError>(
    ["pz-service-account", accountId],
    () => tokensService.account(accountId),
    { shouldRetryOnError: (refusal: TPzError) => !CLOSED.has(refusal.code) }
  );

  if (error && CLOSED.has(error.code)) return <NotFound />;

  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="api" current={data?.name ?? ""} />}>
      <PageHead title={data?.name ?? t("pz-settings:pages.api")} />
      {data ? (
        <ServiceAccount
          account={data}
          onChanged={(next) => void (next ? mutate(next, { revalidate: false }) : mutate())}
        />
      ) : error ? (
        <CouldNotLoad title={t("pz-tokens:account.could_not_load")} retry={mutate} />
      ) : (
        <Loader className="flex flex-col gap-3">
          <Loader.Item height="80px" />
          <Loader.Item height="160px" />
          <Loader.Item height="160px" />
        </Loader>
      )}
    </SettingsContentWrapper>
  );
}
