// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { AudienceEntry } from "@/orgdesk/components/audience-entry";
import { accessService } from "@/orgdesk/services/access.service";
import type { TGrant } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";

type Props = {
  grants: TGrant[] | undefined;
  onChanged: () => Promise<unknown>;
  /** A list without the history, for a side panel. */
  isNarrow?: boolean;
};

const nameOf = ({ audience }: TGrant) => audience.map(({ label }) => label).join(", ");

const entriesOf = ({ audience }: TGrant) => (
  <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
    {audience.map((entry) => (
      <AudienceEntry key={`${entry.kind}:${entry.id}`} entry={entry} />
    ))}
  </div>
);

/** Who has which role in one place, and a button that takes it away. */
export function GrantsTable({ grants, onChanged, isNarrow }: Props) {
  const { t } = useTranslation();
  const [removing, setRemoving] = useState<TGrant | null>(null);
  const [isRemoving, setIsRemoving] = useState(false);

  const remove = async () => {
    if (!removing) return;
    setIsRemoving(true);
    try {
      await accessService.revoke(removing.id);
      await onChanged();
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-access:grants.not_removed"),
        message: message || t("od-common:try_again"),
      });
    }
    setIsRemoving(false);
    setRemoving(null);
  };

  const removeButton = (grant: TGrant) => (
    <IconButton
      variant="ghost"
      size="sm"
      aria-label={t("od-access:remove", { name: nameOf(grant) })}
      icon={<Icon icon={CloseOutline} />}
      onClick={() => setRemoving(grant)}
    />
  );

  const columns: DataTableColumn<TGrant>[] = [
    { key: "name", content: t("name"), tdRender: entriesOf },
    { key: "role", content: t("od-access:grants.role"), tdRender: ({ role }) => role.name.label },
    { key: "by", content: t("od-access:grants.added_by"), tdRender: ({ by }) => <bdi>{by?.display_name}</bdi> },
    { key: "since", content: t("od-access:grants.since"), tdRender: ({ since }) => renderFormattedDate(since) },
    {
      key: "actions",
      content: "",
      padding: "trigger",
      tdRender: (grant) => <div className="flex justify-end px-2 py-1">{removeButton(grant)}</div>,
    },
  ];

  return (
    <>
      {isNarrow ? (
        <ul className="flex flex-col">
          {grants?.map((grant) => (
            <li key={grant.id} className="flex min-h-12 items-center gap-2 text-body-xs-regular text-primary">
              <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                {entriesOf(grant)}
                <span className="text-caption-md-regular text-tertiary">{grant.role.name.label}</span>
              </div>
              {removeButton(grant)}
            </li>
          ))}
        </ul>
      ) : (
        <DataTable columns={columns} data={grants ?? []} keyExtractor={({ id }) => id} isLoading={!grants} />
      )}
      <ConfirmDialog
        isOpen={!!removing}
        isSubmitting={isRemoving}
        title={t("od-access:grants.remove.title")}
        content={
          removing && t("od-access:grants.remove.text", { name: nameOf(removing), role: removing.role.name.label })
        }
        primaryButtonText={{
          default: t("od-access:grants.remove.button"),
          loading: t("od-access:grants.remove.button"),
        }}
        handleClose={() => setRemoving(null)}
        handleSubmit={remove}
      />
    </>
  );
}
