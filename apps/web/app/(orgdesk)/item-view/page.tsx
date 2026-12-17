// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import useSWR from "swr";
import { WorkItemsOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Header } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { useUser } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import { NotFound } from "@/orgdesk/components/not-found";
import { AccessBanner } from "@/orgdesk/emergency/access-banner";
import { ReadOnlyItem } from "@/orgdesk/emergency/read-only-item";
import { emergencyService } from "@/orgdesk/services/emergency.service";
import type { TReadOnlyItem } from "@/orgdesk/services/emergency.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { Route } from "./+types/page";

const isGone = (error: TOdError | undefined) => error?.code === "not_found";

/** An item that was opened with emergency access. */
export default function ItemViewPage({ params: { workspaceSlug, number } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { data: user } = useUser();
  const { data, error, mutate } = useSWR<TReadOnlyItem, TOdError>(
    user && ["od-item-view", user.id, number],
    () => emergencyService.read(number),
    // The links to the files work for an hour at most.
    { shouldRetryOnError: (refusal) => !isGone(refusal), refreshInterval: 30 * 60 * 1000 }
  );
  const access = data?.od.access;
  const isOpenInPlane = !!data && !access;

  useEffect(() => {
    if (isOpenInPlane) router.replace(`/${workspaceSlug}/browse/${number}`);
  }, [isOpenInPlane, router, workspaceSlug, number]);

  // The page that is still open when the time is up shows the item no longer.
  useEffect(() => {
    if (!access) return;
    const timer = setTimeout(() => void mutate(), new Date(access.expires_at).getTime() - Date.now() + 1000);
    return () => clearTimeout(timer);
  }, [access, mutate]);

  // Plane keeps the last answer when a later one is a refusal.
  if (isGone(error)) return <NotFound />;

  const body = () => {
    if (data && access)
      return (
        <>
          <AccessBanner {...access} />
          <div className="min-h-0 flex-1">
            <ReadOnlyItem item={data} />
          </div>
        </>
      );
    if (error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("od-emergency:could_not_load")}
          rootClassName="m-auto"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    return (
      <Loader className="flex flex-col gap-3 p-8">
        <Loader.Item height="30px" width="40%" />
        <Loader.Item height="15px" width="60%" />
        <Loader.Item height="15px" width="60%" />
      </Loader>
    );
  };

  return (
    <>
      <PageHead title={data ? `${data.od.number} ${data.name}` : number} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={data?.od.number ?? number}
                      icon={<WorkItemsOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                />
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <div className="flex h-full min-h-0 w-full flex-col overflow-hidden">{body()}</div>
    </>
  );
}
