// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useParams } from "react-router";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { InputField } from "@makeplane/propel/components/input-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { AddOutline, SearchOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { useAppRouter } from "@/hooks/use-app-router";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TClientRow } from "@/projectzero/services/clients.service";
import { ClientDialog } from "./client-dialog";
import { ClientLogo } from "./client-logo";
import { refreshClients, useClientList } from "./use-clients";

/** The clients the reader may see: all of them for whoever manages clients, otherwise those of their projects. */
export function ClientsList() {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug = "" } = useParams();
  const [showsArchived, setShowsArchived] = useState(false);
  const [words, setWords] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const { data, error, mutate } = useClientList(showsArchived);
  const manages = !!data?.can.includes("manage");
  const wanted = words.trim().toLocaleLowerCase();
  const rows = (data?.results ?? []).filter((row) => !wanted || row.name.toLocaleLowerCase().includes(wanted));
  const href = (id: string) => `/${workspaceSlug}/clients/${id}`;

  const columns: DataTableColumn<TClientRow>[] = [
    {
      key: "name",
      content: t("pz-clients:column.name"),
      tdRender: (client) => (
        <div className="flex min-w-48 items-center gap-2 py-1">
          <ClientLogo client={client} />
          <Link href={href(client.id)} className="truncate text-body-sm-medium text-primary hover:underline">
            <bdi>{client.name}</bdi>
          </Link>
          {client.archived_at && <Badge variant="neutral" size="sm" label={t("pz-clients:archived")} />}
        </div>
      ),
    },
    {
      key: "projects",
      content: t("pz-clients:column.projects"),
      tdRender: (client) => <span className="text-secondary tabular-nums">{client.projects}</span>,
    },
    {
      key: "contacts",
      content: t("pz-clients:column.contacts"),
      tdRender: (client) => <span className="text-secondary tabular-nums">{client.contacts}</span>,
    },
  ];

  const body = () => {
    if (error && !data) return <CouldNotLoad title={t("pz-clients:could_not_load")} retry={mutate} />;
    if (data && data.results.length === 0)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="unknown"
          title={t("pz-clients:empty.title")}
          description={t(manages ? "pz-clients:empty.manager" : "pz-clients:empty.reader")}
          actions={
            manages
              ? [{ label: t("pz-clients:new"), onClick: () => setIsCreating(true), variant: "primary" }]
              : undefined
          }
        />
      );
    if (data && rows.length === 0)
      return <p className="py-6 text-center text-body-sm-regular text-secondary">{t("pz-clients:nothing_found")}</p>;
    return <DataTable columns={columns} data={rows} keyExtractor={({ id }) => id} isLoading={!data} />;
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="w-full max-w-xs">
          <InputField
            size="md"
            type="search"
            orientation="vertical"
            dir="auto"
            value={words}
            placeholder={t("pz-clients:search")}
            aria-label={t("pz-clients:search")}
            startIcon={<Icon icon={SearchOutline} tint="tertiary" />}
            onChange={(event) => setWords(event.target.value)}
          />
        </div>
        <SwitchField
          size="md"
          switchSize="sm"
          label={t("pz-clients:show_archived")}
          checked={showsArchived}
          onCheckedChange={setShowsArchived}
        />
        {manages && (
          <div className="ms-auto">
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              icon={<AddOutline />}
              label={t("pz-clients:new")}
              onClick={() => setIsCreating(true)}
            />
          </div>
        )}
      </div>
      {body()}
      {isCreating && (
        <ClientDialog
          onClose={() => setIsCreating(false)}
          onSaved={(made) => {
            setIsCreating(false);
            void refreshClients();
            router.push(href(made.id));
          }}
        />
      )}
    </div>
  );
}
