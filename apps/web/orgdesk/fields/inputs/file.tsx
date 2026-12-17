// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { AttachOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { cn, getFileURL } from "@plane/utils";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import type { TFileValue } from "../types";
import { FieldFrame, OpenLink, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

const NO_FILE: TFileValue = { id: "", name: "", size: 0 };

/** One of the files that are attached to the work item. An item that does not exist yet has none, and no field either. */
export const FileInput = observer(function FileInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description, projectId, itemId } = props;
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const { attachment: store } = useIssueDetail();
  if (!itemId || !projectId || !workspaceSlug) return null;

  const { variant, className } = pickerLook(compact);
  const chosen = value && typeof value === "object" && "size" in value ? value : null;
  const placeholder = t(compact ? "common.none" : "od-fields:choose_file");
  const address = `/api/assets/v2/workspaces/${workspaceSlug}/projects/${projectId}/issues/${itemId}/attachments/`;

  const find = async ({ search = "" }: { search?: string }) => {
    if (!store.getAttachmentsByIssueId(itemId)) await store.fetchAttachments(workspaceSlug, projectId, itemId);
    const results = (store.getAttachmentsByIssueId(itemId) ?? []).flatMap((fileId): TFileValue[] => {
      const file = store.getAttachmentById(fileId);
      const isMeant = file?.attributes.name.toLowerCase().includes(search.trim().toLowerCase());
      return file && isMeant ? [{ id: file.id, name: file.attributes.name, size: file.attributes.size }] : [];
    });
    return { results };
  };

  return (
    <FieldFrame
      compact={compact}
      id={id}
      label={label}
      description={description}
      required={field.required}
      error={error}
    >
      <div className={cn("flex h-full min-w-0 items-center gap-1", compact && "pe-2")}>
        <Select<TFileValue>
          infinite
          value={chosen}
          getValues={find}
          getOptionValue={(file) => file.id}
          getOptionLabel={(file) => file.name || t("common.none")}
          headerItems={field.required || !chosen ? undefined : [NO_FILE]}
          onChange={(fileId) => {
            const file = store.getAttachmentById(fileId);
            onChange(file ? { id: file.id, name: file.attributes.name, size: file.attributes.size } : null);
          }}
          placeholder={placeholder}
          emptyMessage={<span className="whitespace-normal">{t("od-fields:no_files")}</span>}
          disabled={disabled}
        >
          <Select.Trigger<TFileValue>
            variant={variant}
            className={className}
            prependIcon={chosen || !compact ? <AttachOutline /> : undefined}
            tooltip={compact ? { heading: label } : undefined}
          >
            <span className="min-w-0 grow truncate text-start">
              <bdi>{chosen?.name ?? placeholder}</bdi>
            </span>
          </Select.Trigger>
        </Select>
        {chosen && <OpenLink href={getFileURL(`${address}${chosen.id}/`) ?? ""} name={chosen.name} />}
      </div>
    </FieldFrame>
  );
});
