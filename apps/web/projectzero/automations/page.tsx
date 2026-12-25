// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import { useSearchParams } from "react-router";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { Icon } from "@makeplane/propel/components/icon";
import { AutomationsOutline, SearchOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Header } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { OneOf } from "./flow/fields/pick";
import { NewWindow } from "./list/new-window";
import { Rows } from "./list/rows";
import { useManagedPlaces } from "./list/use-places";
import { placeOf, scopeKey, visibleRows, type RowFilter } from "./model";
import { automation } from "./service";
import { AutomationTabs } from "./tabs";

const EMPTY: Omit<RowFilter, "place"> = { search: "", state: "", result: "" };

/** All automations that the reader manages. */
export const Automations = observer(function Automations({ workspaceSlug }: { workspaceSlug: string }) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const [params, setParams] = useSearchParams();
  const department = params.get("department");
  const wanted = department ? scopeKey({ department }) : (params.get("project") ?? params.get("place") ?? "");
  const [filter, setFilter] = useState(EMPTY);
  const [isMaking, setIsMaking] = useState(false);
  const { places, kinds, error: noPlaces, reload } = useManagedPlaces();
  const list = useSWR(
    user && places?.length ? ["pz-automations", user.id, workspaceSlug, currentLocale] : null,
    automation.list,
    { shouldRetryOnError: false }
  );
  // An address may name a place that the reader does not manage any more.
  const place = places?.some(({ id }) => id === wanted) ? wanted : "";
  const choosePlace = (id: string) =>
    setParams(!id ? {} : "organization" in placeOf(id) ? { place: id } : (placeOf(id) as Record<string, string>), {
      replace: true,
    });
  const rows = visibleRows(list.data ?? [], places ?? [], { ...filter, place });
  const isFiltered = !!(place || filter.search || filter.state || filter.result);
  const title = t("pz-automation:title");
  const create = (size: "md" | "lg") => (
    <Button
      variant="primary"
      size={size}
      stretch="auto"
      label={t("pz-automation:new")}
      onClick={() => setIsMaking(true)}
    />
  );

  const body = () => {
    if (noPlaces || list.error)
      return (
        <CouldNotLoad
          title={t("pz-automation:load_failed")}
          retry={() => {
            reload();
            void list.mutate();
          }}
        />
      );
    if (places && !places.length)
      return <EmptyStateDetailed align="center" assetKey="unknown" title={t("pz-automation:unavailable")} />;
    if (!list.data)
      return (
        <Loader className="flex flex-col gap-2">
          <Loader.Item height="64px" />
          <Loader.Item height="64px" />
          <Loader.Item height="64px" />
        </Loader>
      );
    if (!list.data.length)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="unknown"
          title={t("pz-automation:empty")}
          description={t("pz-automation:empty_about")}
          customButton={create("lg")}
        />
      );
    if (!rows.length)
      return (
        <div className="flex flex-col items-center gap-3 rounded-lg border border-subtle px-5 py-12">
          <p role="status" className="text-body-sm-regular text-secondary">
            {t("pz-automation:no_match")}
          </p>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-automation:show_all")}
            onClick={() => {
              setFilter(EMPTY);
              choosePlace("");
            }}
          />
        </div>
      );
    return (
      <Rows
        workspaceSlug={workspaceSlug}
        rows={rows}
        places={places ?? []}
        kinds={kinds}
        changed={() => void list.mutate()}
      />
    );
  };

  const set = (change: Partial<typeof EMPTY>) => setFilter({ ...filter, ...change });
  return (
    <>
      <PageHead title={title} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={title}
                      icon={<AutomationsOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                  isLast
                />
              </Breadcrumbs>
            </Header.LeftItem>
            {!!places?.length && <Header.RightItem>{create("md")}</Header.RightItem>}
          </Header>
        }
      />
      <ContentWrapper>
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-5 px-page-x py-5">
          <AutomationTabs workspaceSlug={workspaceSlug} current="rules" />
          {/* The page's bar and the tab show the title already. */}
          <h1 className="sr-only">{title}</h1>
          {!!list.data?.length && (
            <div className="grid grid-cols-2 gap-2 md:grid-cols-[minmax(12rem,1fr)_13rem_9rem_10rem]">
              <div className="max-md:col-span-2">
                <InputField
                  type="search"
                  dir="auto"
                  size="lg"
                  orientation="vertical"
                  value={filter.search}
                  placeholder={t("pz-automation:search")}
                  aria-label={t("pz-automation:search")}
                  startIcon={<Icon icon={SearchOutline} tint="tertiary" />}
                  onChange={(event) => set({ search: event.target.value })}
                />
              </div>
              {(places?.length ?? 0) > 1 && (
                <div className="max-md:col-span-2">
                  <OneOf
                    label={t("pz-automation:place")}
                    value={place}
                    options={places!}
                    empty={t("pz-automation:all")}
                    onChange={choosePlace}
                  />
                </div>
              )}
              <OneOf
                label={t("pz-automation:state.label")}
                value={filter.state}
                options={["on", "off"].map((id) => ({ id, name: t(`pz-automation:state.${id}`) }))}
                empty={t("pz-automation:state.all")}
                onChange={(state) => set({ state })}
              />
              <OneOf
                label={t("pz-automation:result.label")}
                value={filter.result}
                options={[
                  ...["done", "failed", "waiting", "stopped"].map((id) => ({ id, name: t(`pz-flow:outcome.${id}`) })),
                  { id: "none", name: t("pz-automation:no_runs") },
                ]}
                empty={t("pz-automation:result.all")}
                onChange={(result) => set({ result })}
              />
            </div>
          )}
          {body()}
          {isFiltered && rows.length > 0 && (
            <p role="status" className="sr-only">
              {t("pz-automation:count", { n: rows.length })}
            </p>
          )}
        </div>
      </ContentWrapper>
      {isMaking && !!places?.length && (
        <NewWindow
          workspaceSlug={workspaceSlug}
          places={places}
          initial={place}
          kinds={kinds}
          close={() => setIsMaking(false)}
        />
      )}
    </>
  );
});
