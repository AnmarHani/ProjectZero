// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { peopleService } from "@/orgdesk/services/people.service";
import type { TInvitation, TNewInvitation } from "@/orgdesk/services/people.service";

type Props = {
  slug: string;
  invitations: TInvitation[] | undefined;
  onChanged: () => Promise<unknown>;
  onRenewed: (made: TNewInvitation[]) => Promise<void>;
};

/** Invitations that nobody has used yet. A link was shown once; sending again makes a new one. */
export function InvitationsTable({ slug, invitations, onChanged, onRenewed }: Props) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState("");
  const [cancelling, setCancelling] = useState<TInvitation | null>(null);

  const run = async (id: string, work: () => Promise<unknown>) => {
    setBusy(id);
    try {
      await work();
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({ type: "error", title: t("od-units:not_saved"), message: message || t("od-common:try_again") });
    }
    setBusy("");
  };

  const columns: DataTableColumn<TInvitation>[] = [
    {
      key: "email",
      content: t("od-people:email"),
      tdRender: ({ email }) => <bdi className="block max-w-80 truncate text-body-xs-medium text-primary">{email}</bdi>,
    },
    {
      key: "expires",
      content: t("od-people:link_until"),
      tdRender: ({ od }) =>
        od.expired ? (
          <Badge variant="warning" size="sm" label={t("od-people:expired")} />
        ) : (
          <span className="text-body-xs-regular text-secondary">{renderFormattedDate(od.expires_at ?? "")}</span>
        ),
    },
    {
      key: "actions",
      content: "",
      tdRender: (row) => (
        <div className="flex justify-end gap-2">
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("od-people:send_again")}
            loading={busy === row.id}
            disabled={!!busy}
            onClick={() => void run(row.id, async () => onRenewed(await peopleService.invite(slug, [row.email])))}
          />
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("od-people:cancel.do")}
            disabled={!!busy}
            onClick={() => setCancelling(row)}
          />
        </div>
      ),
    },
  ];

  return (
    <>
      <DataTable columns={columns} data={invitations ?? []} keyExtractor={({ id }) => id} isLoading={!invitations} />
      <ConfirmDialog
        isOpen={!!cancelling}
        handleClose={() => setCancelling(null)}
        handleSubmit={async () => {
          if (!cancelling) return;
          await run(cancelling.id, () => peopleService.cancelInvitation(slug, cancelling.id).then(onChanged));
          setCancelling(null);
        }}
        isSubmitting={!!busy}
        title={t("od-people:cancel.title")}
        content={t("od-people:cancel.text", { email: cancelling?.email ?? "" })}
        primaryButtonText={{ loading: t("od-people:cancel.do"), default: t("od-people:cancel.do") }}
        secondaryButtonText={t("od-people:cancel.keep")}
      />
    </>
  );
}
