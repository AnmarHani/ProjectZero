// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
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
import { NotFound } from "@/projectzero/components/not-found";
import { AccessBanner } from "@/projectzero/emergency/access-banner";
import { ReadOnlyItem } from "@/projectzero/emergency/read-only-item";
import { emergencyService } from "@/projectzero/services/emergency.service";
import type { TReadOnlyItem } from "@/projectzero/services/emergency.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { Route } from "./+types/page";

const isGone = (error: TPzError | undefined) => error?.code === "not_found";

/** An item that was opened with emergency access. */
export default function ItemViewPage({ params: { workspaceSlug, number } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { data: user } = useUser();
  const [ended, setEnded] = useState<string>();
  const closed = ended === number;
  const { data, error, mutate } = useSWR<TReadOnlyItem, TPzError>(
    user && !closed && ["pz-item-view", user.id, number],
    () => emergencyService.read(number),
    { shouldRetryOnError: (refusal) => !isGone(refusal) }
  );
  const access = !error && !closed && data?.pz.access;
  const end = () => {
    setEnded(number);
    void mutate(undefined, { revalidate: false });
  };
  const isOpenInPlane = !!data && !error && !closed && !data.pz.access;

  useEffect(() => {
    if (isOpenInPlane) router.replace(`/${workspaceSlug}/browse/${number}`);
  }, [isOpenInPlane, router, workspaceSlug, number]);

  // The page that is still open when the time is up shows the item no longer.
  useEffect(() => {
    if (!access) return;
    const timer = setTimeout(
      () => {
        setEnded(number);
        void mutate(undefined, { revalidate: false });
      },
      new Date(access.expires_at).getTime() - Date.now()
    );
    return () => clearTimeout(timer);
  }, [access, mutate, number]);

  // Plane keeps the last answer when a later one is a refusal.
  if (isGone(error)) return <NotFound />;

  const body = () => {
    if (closed)
      return (
        <p role="status" className="m-auto p-5 text-body-sm-regular text-secondary">
          {t("pz-emergency:banner.ended")}
        </p>
      );
    if (data && access)
      return (
        <>
          <AccessBanner {...access} number={data.pz.number} onEnd={end} />
          <div className="min-h-0 flex-1">
            <ReadOnlyItem item={data} />
          </div>
        </>
      );
    if (error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-emergency:could_not_load")}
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
      <PageHead title={data && access ? `${data.pz.number} ${data.name}` : number} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={data?.pz.number ?? number}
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
