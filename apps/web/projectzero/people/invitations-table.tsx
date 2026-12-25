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
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { peopleService } from "@/projectzero/services/people.service";
import type { TInvitation, TNewInvitation } from "@/projectzero/services/people.service";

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
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-units:not_saved"), message: message || t("pz-common:try_again") });
    }
    setBusy("");
  };

  const columns: DataTableColumn<TInvitation>[] = [
    {
      key: "email",
      content: t("pz-people:email"),
      tdRender: ({ email }) => <bdi className="block max-w-80 truncate text-body-xs-medium text-primary">{email}</bdi>,
    },
    {
      key: "expires",
      content: t("pz-people:link_until"),
      tdRender: ({ pz }) =>
        pz.expired ? (
          <Badge variant="warning" size="sm" label={t("pz-people:expired")} />
        ) : (
          <span className="text-body-xs-regular text-secondary">{renderFormattedDate(pz.expires_at ?? "")}</span>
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
            label={t("pz-people:send_again")}
            loading={busy === row.id}
            disabled={!!busy}
            onClick={() => void run(row.id, async () => onRenewed(await peopleService.invite(slug, [row.email])))}
          />
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("pz-people:cancel.do")}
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
        title={t("pz-people:cancel.title")}
        content={t("pz-people:cancel.text", { email: cancelling?.email ?? "" })}
        primaryButtonText={{ loading: t("pz-people:cancel.do"), default: t("pz-people:cancel.do") }}
        secondaryButtonText={t("pz-people:cancel.keep")}
      />
    </>
  );
}
