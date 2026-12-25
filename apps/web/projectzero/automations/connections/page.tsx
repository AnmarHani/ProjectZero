// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import {
  AutomationsOutline,
  DeleteOutline,
  EditOutline,
  MoreHorizontalOutline,
  VerifiedOutline,
} from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Header } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { Window } from "../flow/window";
import type { Connection, Connections, Owner } from "../model";
import { automation } from "../service";
import { AutomationTabs } from "../tabs";
import { KindIcon, Standing } from "./look";
import { useConnections } from "./use-connections";
import { ConnectionWindow } from "./window";

const isSame = (one: Owner, other: Owner) => JSON.stringify(one) === JSON.stringify(other);

/** The accounts at other services that automations of the reader can use. */
export const ConnectionsPage = observer(function ConnectionsPage({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const { data, error, reload } = useConnections();
  const [isAdding, setIsAdding] = useState(false);
  const [opened, setOpened] = useState<Connection | null>(null);
  const [leaving, setLeaving] = useState<Connection | null>(null);
  const title = t("pz-automation:connections.title");
  const add = (size: "md" | "lg") => (
    <Button
      variant="primary"
      size={size}
      stretch="auto"
      label={t("pz-automation:connections.add")}
      onClick={() => setIsAdding(true)}
    />
  );
  const body = () => {
    if (error && !data) return <CouldNotLoad title={t("pz-automation:connections.load_failed")} retry={reload} />;
    if (!data)
      return (
        <Loader className="flex flex-col gap-2">
          <Loader.Item height="64px" />
          <Loader.Item height="64px" />
        </Loader>
      );
    if (!data.places.length && !data.results.length)
      return <EmptyStateDetailed align="center" assetKey="unknown" title={t("pz-automation:unavailable")} />;
    if (!data.results.length)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="unknown"
          title={t("pz-automation:connections.empty")}
          description={t("pz-automation:connections.empty_about")}
          customButton={add("lg")}
        />
      );
    return (
      <>
        <p className="text-body-xs-regular text-secondary">{t("pz-automation:connections.about")}</p>
        <ul aria-label={title} className="divide-y divide-subtle rounded-lg border border-subtle">
          {data.results.map((row) => (
            <ConnectionRow
              key={row.id}
              row={row}
              known={data}
              open={() => setOpened(row)}
              remove={() => setLeaving(row)}
            />
          ))}
        </ul>
      </>
    );
  };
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
                      label={t("pz-automation:title")}
                      href={`/${workspaceSlug}/automations/`}
                      icon={<AutomationsOutline className="size-4 text-tertiary" />}
                    />
                  }
                />
                <Breadcrumbs.Item component={<BreadcrumbLink label={title} isLast />} isLast />
              </Breadcrumbs>
            </Header.LeftItem>
            {!!data?.places.length && <Header.RightItem>{add("md")}</Header.RightItem>}
          </Header>
        }
      />
      <ContentWrapper>
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-5 px-page-x py-5">
          <AutomationTabs workspaceSlug={workspaceSlug} current="connections" />
          <h1 className="sr-only">{title}</h1>
          {body()}
        </div>
      </ContentWrapper>
      {data && isAdding && <ConnectionWindow known={data} close={() => setIsAdding(false)} />}
      {data && opened && <ConnectionWindow known={data} connection={opened} close={() => setOpened(null)} />}
      {leaving && (
        <RemoveWindow
          row={leaving}
          close={() => {
            setLeaving(null);
            void reload();
          }}
        />
      )}
    </>
  );
});

type RowProps = { row: Connection; known: Connections; open: () => void; remove: () => void };

function ConnectionRow({ row, known, open, remove }: RowProps) {
  const { t } = useTranslation();
  const { keep, reload } = useConnections();
  const [isChecking, setIsChecking] = useState(false);
  const kind = known.kinds.find((each) => each.kind === row.kind);
  const place = known.places.find((each) => isSame(each.place, row.place))?.label;
  // The address of a channel is its secret, so its server says nothing.
  const about = row.account || (kind?.needs.includes("hosts") ? row.hosts.join(", ") : "");
  const isReady = row.state === "ok" || row.state === "failed";
  const check = async () => {
    setIsChecking(true);
    try {
      const checked = await automation.checkConnection(row.id);
      await keep(checked);
      if (checked.state === "ok")
        setToast({ type: "success", title: t("pz-automation:connections.works", { name: row.name }) });
    } catch (problem) {
      setToast({ type: "error", title: (problem as TPzError).message || t("pz-common:try_again") });
      void reload();
    } finally {
      setIsChecking(false);
    }
  };
  return (
    <li
      data-connection={row.id}
      className="relative flex items-center gap-x-4 gap-y-2 px-4 py-3 first:rounded-t-lg last:rounded-b-lg hover:bg-layer-transparent-hover max-md:flex-wrap"
    >
      <KindIcon kind={row.kind} />
      <span className="flex min-w-0 flex-1 flex-col max-md:basis-[calc(100%-8rem)]">
        <button
          type="button"
          onClick={open}
          className="w-fit max-w-full truncate rounded-sm text-start text-body-sm-medium text-primary after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:rounded-lg focus-visible:after:outline-2 focus-visible:after:outline-accent-strong"
        >
          <bdi>{row.name}</bdi>
        </button>
        <span className="flex min-w-0 gap-x-3 text-caption-md-regular text-tertiary max-md:flex-col">
          {row.name !== kind?.label && <span className="shrink-0">{kind?.label}</span>}
          {place && <bdi className="max-w-full shrink-0 truncate">{place}</bdi>}
          {about && <bdi className="truncate">{about}</bdi>}
        </span>
      </span>
      <span
        role="status"
        className="w-72 shrink-0 max-md:order-last max-md:w-full"
        title={row.checked_at ? dateAndTime(row.checked_at) : undefined}
      >
        <Standing row={row} />
      </span>
      <span className="relative z-1">
        <Menu>
          <MenuTrigger
            render={
              <IconButton
                variant="ghost"
                size="md"
                loading={isChecking}
                aria-label={t("pz-automation:more", { name: row.name })}
                icon={<Icon icon={MoreHorizontalOutline} />}
              />
            }
          />
          <MenuContent align="end">
            {isReady && (
              <MenuItem
                label={t("pz-automation:connections.check")}
                icon={<Icon icon={VerifiedOutline} />}
                onClick={() => void check()}
              />
            )}
            <MenuItem label={t("pz-automation:edit")} icon={<Icon icon={EditOutline} />} onClick={open} />
            <MenuItem
              label={t("common.delete")}
              icon={<Icon icon={DeleteOutline} />}
              variant="danger"
              onClick={remove}
            />
          </MenuContent>
        </Menu>
      </span>
    </li>
  );
}

/** Asks before a connection goes, and once more when automations would fail without it. */
function RemoveWindow({ row, close }: { row: Connection; close: () => void }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [used, setUsed] = useState<{ message: string; flows: { id: string; name: string }[] } | null>(null);
  const remove = async () => {
    setBusy(true);
    setError("");
    try {
      await automation.removeConnection(row.id, !!used);
      setToast({ type: "success", title: t("pz-automation:connections.removed") });
      close();
    } catch (problem) {
      const { code, message, details } = problem as TPzError;
      if (code === "connection_in_use")
        setUsed({ message, flows: (details.flows ?? []) as { id: string; name: string }[] });
      else setError(message || t("pz-common:try_again"));
      setBusy(false);
    }
  };
  return (
    <Window
      size="sm"
      title={t("pz-automation:connections.remove")}
      about={used ? used.message : t("pz-automation:connections.remove_about", { name: row.name })}
      close={close}
      busy={busy}
      error={error}
      act={() => void remove()}
      actions={
        <Button
          type="submit"
          variant="danger"
          size="md"
          stretch="auto"
          loading={busy}
          label={t(used ? "pz-automation:connections.remove_anyway" : "common.delete")}
        />
      }
    >
      {!!used?.flows.length && (
        <ul className="list-disc ps-5 text-body-sm-regular text-primary">
          {used.flows.map(({ id, name }) => (
            <li key={id}>
              <bdi>{name}</bdi>
            </li>
          ))}
        </ul>
      )}
    </Window>
  );
}
