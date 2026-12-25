// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import { useParams } from "react-router";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { ArchiveOutline, DeleteOutline, EditOutline, UndoOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useAppRouter } from "@/hooks/use-app-router";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import { isolated } from "@/projectzero/i18n/label";
import { ReportsTable } from "@/projectzero/reports/reports-table";
import { clientsService } from "@/projectzero/services/clients.service";
import type { TClient, TClientProject, TContact } from "@/projectzero/services/clients.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { ClientDialog } from "./client-dialog";
import { ClientLogo } from "./client-logo";
import { refreshClients, useClient } from "./use-clients";

type TAsk = "archive" | "delete" | null;

/** One client: its projects that the reader may open with their progress, its contacts and its notes. */
export function ClientPage({ clientId }: { clientId: string }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug = "" } = useParams();
  const { data: client, error, mutate } = useClient(clientId);
  const [isChanging, setIsChanging] = useState(false);
  const [asking, setAsking] = useState<TAsk>(null);
  const [busy, setBusy] = useState(false);

  if (error?.code === "not_found") return <NotFound />;
  if (error && !client) return <CouldNotLoad title={t("pz-clients:could_not_load_one")} retry={mutate} />;
  if (!client)
    return (
      <Loader className="flex flex-col gap-6">
        <Loader.Item height="48px" />
        <Loader.Item height="120px" />
        <Loader.Item height="120px" />
      </Loader>
    );

  const manages = client.can.includes("manage");
  const name = isolated(client.name);

  const act = async (step: () => Promise<TClient | void>, done: string) => {
    setBusy(true);
    try {
      const after = await step();
      if (after) await mutate(after, { revalidate: false });
      void refreshClients();
      setToast({ type: "success", title: done });
      return true;
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("pz-clients:not_changed"),
        message: (refusal as TPzError).message || t("pz-common:try_again"),
      });
      return false;
    } finally {
      setBusy(false);
      setAsking(null);
    }
  };

  const remove = async () => {
    const removed = await act(() => clientsService.remove(client.id), t("pz-clients:deleted", { name }));
    if (removed) router.push(`/${workspaceSlug}/clients`);
  };

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-start gap-4">
        <ClientLogo client={client} size="lg" />
        <div className="flex min-w-0 flex-1 basis-56 flex-col gap-1">
          <h1 className="flex flex-wrap items-center gap-2 text-h4-medium text-primary">
            <bdi className="break-words">{client.name}</bdi>
            {client.archived_at && <Badge variant="neutral" size="sm" label={t("pz-clients:archived")} />}
          </h1>
          {manages && client.has_projects && !client.archived_at && (
            <p className="text-body-xs-regular text-tertiary">{t("pz-clients:archive_not_delete")}</p>
          )}
        </div>
        {manages && (
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              icon={<EditOutline />}
              label={t("pz-clients:change")}
              onClick={() => setIsChanging(true)}
            />
            {client.archived_at ? (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                icon={<UndoOutline />}
                label={t("pz-clients:restore")}
                loading={busy}
                onClick={() => void act(() => clientsService.restore(client.id), t("pz-clients:restored", { name }))}
              />
            ) : (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                icon={<ArchiveOutline />}
                label={t("pz-clients:archive")}
                onClick={() => setAsking("archive")}
              />
            )}
            {!client.has_projects && (
              <Button
                variant="danger"
                size="md"
                stretch="auto"
                icon={<DeleteOutline />}
                label={t("pz-clients:delete")}
                onClick={() => setAsking("delete")}
              />
            )}
          </div>
        )}
      </div>

      <Section title={t("pz-clients:projects.title")} count={client.projects.length}>
        {client.projects.length === 0 ? (
          <p className="text-body-sm-regular text-secondary">
            {t(client.has_projects ? "pz-clients:projects.none_open" : "pz-clients:projects.none")}
          </p>
        ) : (
          <ul className="flex flex-col divide-y divide-subtle">
            {client.projects.map((project) => (
              <ProjectRow key={project.id} project={project} href={`/${workspaceSlug}/projects/${project.id}/issues`} />
            ))}
          </ul>
        )}
      </Section>

      {client.reports.length > 0 && (
        <Section title={t("pz-reports:title")} count={client.reports.length}>
          <ReportsTable reports={client.reports} workspaceSlug={workspaceSlug} projects={client.projects} />
        </Section>
      )}

      <Section title={t("pz-clients:contacts.title")} count={client.contacts.length}>
        {client.contacts.length === 0 ? (
          <p className="text-body-sm-regular text-secondary">{t("pz-clients:contacts.none")}</p>
        ) : (
          <ul className="grid gap-3 @min-[40rem]:grid-cols-2">
            {client.contacts.map((contact, index) => (
              // Contacts have no identity of their own; the list is shown as it was saved.
              // oxlint-disable-next-line react/no-array-index-key
              <ContactCard key={index} contact={contact} />
            ))}
          </ul>
        )}
      </Section>

      {client.notes.trim() && (
        <Section title={t("pz-clients:form.notes")}>
          <p dir="auto" className="text-body-sm-regular break-words whitespace-pre-wrap text-secondary">
            {client.notes}
          </p>
        </Section>
      )}

      {isChanging && (
        <ClientDialog
          client={client}
          onClose={() => setIsChanging(false)}
          onSaved={(saved) => {
            setIsChanging(false);
            void mutate(saved, { revalidate: false });
            void refreshClients();
            setToast({ type: "success", title: t("pz-clients:saved") });
          }}
        />
      )}
      <ConfirmDialog
        isOpen={asking === "archive"}
        isSubmitting={busy}
        variant="primary"
        title={t("pz-clients:archive_ask.title", { name })}
        content={t("pz-clients:archive_ask.text")}
        primaryButtonText={{ default: t("pz-clients:archive"), loading: t("pz-clients:archive") }}
        handleClose={() => setAsking(null)}
        handleSubmit={async () => {
          await act(() => clientsService.archive(client.id), t("pz-clients:archived_done", { name }));
        }}
      />
      <ConfirmDialog
        isOpen={asking === "delete"}
        isSubmitting={busy}
        variant="danger"
        title={t("pz-clients:delete_ask.title", { name })}
        content={t("pz-clients:delete_ask.text")}
        primaryButtonText={{ default: t("pz-clients:delete"), loading: t("pz-clients:delete") }}
        handleClose={() => setAsking(null)}
        handleSubmit={remove}
      />
    </div>
  );
}

function Section({ title, count, children }: { title: string; count?: number; children: ReactNode }) {
  return (
    <section aria-label={title} className="@container flex flex-col gap-3">
      <h2 className="flex items-center gap-2 text-h6-medium text-primary">
        {title}
        {count !== undefined && <span className="text-body-sm-regular text-tertiary tabular-nums">{count}</span>}
      </h2>
      {children}
    </section>
  );
}

function ProjectRow({ project, href }: { project: TClientProject; href: string }) {
  const { t } = useTranslation();
  const { done, total } = project.progress;
  const share = total ? Math.round((done / total) * 100) : 0;
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
      <div className="flex min-w-0 flex-1 basis-48 items-center gap-2">
        <span dir="ltr" className="shrink-0 text-body-xs-medium text-tertiary">
          {project.identifier}
        </span>
        <Link href={href} className="truncate text-body-sm-medium text-primary hover:underline">
          <bdi>{project.name}</bdi>
        </Link>
        {project.archived && <Badge variant="neutral" size="sm" label={t("pz-clients:archived")} />}
      </div>
      <div className="flex w-56 items-center gap-2">
        {/* The words beside it say the same, so the bar itself is not read out. */}
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-layer-2" aria-hidden="true">
          <div className="h-full rounded-full bg-accent-primary" style={{ width: `${share}%` }} />
        </div>
        <span className="shrink-0 text-body-xs-regular text-secondary tabular-nums">
          {total ? t("pz-clients:projects.progress", { done, total }) : t("pz-clients:projects.no_work")}
        </span>
      </div>
    </li>
  );
}

function ContactCard({ contact }: { contact: TContact }) {
  return (
    <li className="flex min-w-0 flex-col gap-0.5 rounded-md border border-subtle px-3 py-2.5">
      <span dir="auto" className="text-body-sm-medium text-primary">
        {contact.name}
      </span>
      {contact.role && (
        <span dir="auto" className="text-body-xs-regular text-secondary">
          {contact.role}
        </span>
      )}
      {contact.email && (
        <a
          dir="ltr"
          href={`mailto:${contact.email}`}
          className="truncate text-start text-body-xs-regular text-accent-primary hover:underline"
        >
          {contact.email}
        </a>
      )}
      {contact.phone && (
        <a
          dir="ltr"
          href={`tel:${contact.phone.replace(/[^0-9+]/g, "")}`}
          className="text-start text-body-xs-regular text-accent-primary hover:underline"
        >
          {contact.phone}
        </a>
      )}
      {contact.note && (
        <span dir="auto" className="text-body-xs-regular text-tertiary">
          {contact.note}
        </span>
      )}
    </li>
  );
}
