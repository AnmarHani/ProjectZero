// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { SettingsHeading } from "@/components/settings/heading";
import { AudienceEntry } from "@/orgdesk/components/audience-entry";
import { accessService } from "@/orgdesk/services/access.service";
import type { TGrant } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { useProjectAccess } from "./use-project-access";

type Props = { workspaceSlug: string; projectId: string };

const nameOf = ({ audience }: TGrant) => audience.map(({ label }) => label).join(", ");

/** The groups and departments with a role in the project, below Plane's table of people. */
export const OrgdeskAudienceRows = observer(function OrgdeskAudienceRows({ workspaceSlug, projectId }: Props) {
  const { t } = useTranslation();
  const { audiences, reload } = useProjectAccess(workspaceSlug, projectId);
  const [removing, setRemoving] = useState<TGrant | null>(null);
  const [isRemoving, setIsRemoving] = useState(false);
  if (!audiences?.length) return null;

  const remove = async () => {
    if (!removing) return;
    setIsRemoving(true);
    try {
      await accessService.revoke(removing.id);
      await reload();
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-access:project.not_removed"),
        message: message || t("od-common:try_again"),
      });
    }
    setIsRemoving(false);
    setRemoving(null);
  };

  const columns: DataTableColumn<TGrant>[] = [
    {
      key: "name",
      content: t("name"),
      tdRender: ({ audience }) => (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          {audience.map((entry) => (
            <AudienceEntry key={`${entry.kind}:${entry.id}`} entry={entry} />
          ))}
        </div>
      ),
    },
    {
      key: "role",
      content: t("od-access:project.role"),
      tdRender: ({ role }) => role.name.label,
    },
    {
      key: "since",
      content: t("od-access:project.since"),
      tdRender: ({ since }) => renderFormattedDate(since),
    },
    {
      key: "actions",
      content: "",
      padding: "trigger",
      tdRender: (grant) => (
        <div className="flex justify-end px-2">
          <IconButton
            variant="ghost"
            size="sm"
            aria-label={t("od-access:remove", { name: nameOf(grant) })}
            icon={<Icon icon={CloseOutline} />}
            onClick={() => setRemoving(grant)}
          />
        </div>
      ),
    },
  ];

  return (
    <section className="flex flex-col gap-3 pt-8" aria-label={t("od-access:project.groups")}>
      <SettingsHeading
        variant="h6"
        title={t("od-access:project.groups")}
        description={t("od-access:project.groups_about")}
      />
      <DataTable columns={columns} data={audiences} keyExtractor={({ id }) => id} />
      <ConfirmDialog
        isOpen={!!removing}
        isSubmitting={isRemoving}
        title={t("od-access:project.remove.title")}
        content={
          removing && t("od-access:project.remove.text", { name: nameOf(removing), role: removing.role.name.label })
        }
        primaryButtonText={{ default: t("remove"), loading: t("remove") }}
        handleClose={() => setRemoving(null)}
        handleSubmit={remove}
      />
    </section>
  );
});
