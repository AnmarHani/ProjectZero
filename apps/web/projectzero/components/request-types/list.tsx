// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { ArchiveOutline, CopyOutline, DeleteOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { useUser } from "@/hooks/store/user";
import { useReloadTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestTypeService } from "@/projectzero/services/request-type.service";
import { CopyTypeDialog } from "./copy-dialog";
import { StateChip } from "./state-chip";
import type { TRequestType, TTypeSummary } from "./types";

type Props = {
  departmentId: string;
  hrefOf: (typeId: string) => string;
  onNew: () => void;
  onCopied: (type: TRequestType) => void;
};

/** A published type can be retired. One that was never published leaves nothing behind, so it can be deleted. */
const wayOut = ({ state, version }: TTypeSummary) => {
  if (state === "published") return "retire";
  return version === null ? "delete" : null;
};

export function RequestTypesList({ departmentId, hrefOf, onNew, onCopied }: Props) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const reloadTree = useReloadTree();
  const {
    data: types,
    error,
    mutate,
  } = useSWR(["pz-request-types", currentUser?.id, departmentId], () => requestTypeService.list(departmentId));
  const [leaving, setLeaving] = useState<TTypeSummary | null>(null);
  const [copying, setCopying] = useState<TTypeSummary | null>(null);
  const [isLeaving, setIsLeaving] = useState(false);

  const action = (leaving && wayOut(leaving)) ?? "retire";

  const leave = async () => {
    if (!leaving) return;
    setIsLeaving(true);
    try {
      await (action === "delete" ? requestTypeService.remove(leaving.id) : requestTypeService.retire(leaving.id));
      await mutate();
      void reloadTree();
    } catch (refusal) {
      setToast({
        type: "error",
        title: t(`pz-request-types:${action}.failed`),
        message: (refusal as TPzError).message || t("pz-common:try_again"),
      });
    }
    setIsLeaving(false);
    setLeaving(null);
  };

  const columns: DataTableColumn<TTypeSummary>[] = [
    {
      key: "name",
      content: t("name"),
      tdRender: (type) => (
        <span className="flex items-center gap-2">
          <Logo logo={type.icon} size={16} />
          <Link
            href={hrefOf(type.id)}
            className="max-w-md truncate rounded-xs text-body-xs-medium text-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
          >
            <bdi>{type.name.label}</bdi>
          </Link>
        </span>
      ),
    },
    { key: "state", content: t("pz-request-types:state.title"), tdRender: (type) => <StateChip type={type} /> },
    {
      key: "updated_at",
      content: t("pz-request-types:last_change"),
      tdRender: (type) => (
        <span className="text-body-xs-regular text-secondary">{renderFormattedDate(type.updated_at)}</span>
      ),
    },
    {
      key: "actions",
      content: "",
      padding: "trigger",
      tdRender: (type) => (
        <div className="flex justify-end px-2 py-1">
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="ghost"
                  size="sm"
                  aria-label={t("pz-request-types:more", { name: type.name.label })}
                  icon={<Icon icon={MoreHorizontalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              <MenuItem
                icon={<Icon icon={CopyOutline} />}
                label={t("pz-request-types:copy.action")}
                onClick={() => setCopying(type)}
              />
              {wayOut(type) === "retire" && (
                <MenuItem
                  icon={<Icon icon={ArchiveOutline} />}
                  label={t("pz-request-types:retire.action")}
                  onClick={() => setLeaving(type)}
                />
              )}
              {wayOut(type) === "delete" && (
                <MenuItem
                  variant="danger"
                  icon={<Icon icon={DeleteOutline} />}
                  label={t("common.actions.delete")}
                  onClick={() => setLeaving(type)}
                />
              )}
            </MenuContent>
          </Menu>
        </div>
      ),
    },
  ];

  if (!types && error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("pz-request-types:could_not_load")}
        description={(error as TPzError).message}
        rootClassName="py-20"
        actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
      />
    );
  if (types?.length === 0)
    return (
      <EmptyStateCompact
        assetKey="work-item"
        title={t("pz-request-types:empty.title")}
        description={t("pz-request-types:empty.text")}
        rootClassName="py-20"
        actions={[{ label: t("pz-request-types:new"), onClick: onNew, variant: "primary" }]}
      />
    );
  return (
    <>
      <DataTable columns={columns} data={types ?? []} keyExtractor={({ id }) => id} isLoading={!types} />
      <ConfirmDialog
        isOpen={!!leaving}
        isSubmitting={isLeaving}
        variant={action === "delete" ? "danger" : "warning"}
        title={t(`pz-request-types:${action}.title`)}
        content={t(`pz-request-types:${action}.text`, { name: leaving?.name.label ?? "" })}
        primaryButtonText={{
          default: t(`pz-request-types:${action}.action`),
          loading: t(`pz-request-types:${action}.action`),
        }}
        handleClose={() => setLeaving(null)}
        handleSubmit={leave}
      />
      {copying && <CopyTypeDialog type={copying} onClose={() => setCopying(null)} onCopied={onCopied} />}
    </>
  );
}
