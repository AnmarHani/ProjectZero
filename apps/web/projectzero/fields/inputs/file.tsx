// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { AttachOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { cn, getFileURL } from "@plane/utils";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { filesOf } from "../types";
import type { TFileValue } from "../types";
import { FieldFrame, OpenLink, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

const NO_FILE: TFileValue = { id: "", name: "", size: 0 };

/** Of the files that are attached to the work item, one or several. An item that does not exist yet has none, and no
 * field either. */
export const FileInput = observer(function FileInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description, projectId, itemId } = props;
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const { attachment: store } = useIssueDetail();
  if (!itemId || !projectId || !workspaceSlug) return null;

  const { variant, className } = pickerLook(compact);
  const chosen = filesOf(value);
  const isMultiple = field.type === "files";
  const placeholder = t(compact ? "common.none" : "pz-fields:choose_file");
  const address = `/api/assets/v2/workspaces/${workspaceSlug}/projects/${projectId}/issues/${itemId}/attachments/`;

  const fileWith = (fileId: string): TFileValue[] => {
    const file = store.getAttachmentById(fileId);
    return file ? [{ id: file.id, name: file.attributes.name, size: file.attributes.size }] : [];
  };
  const find = async ({ search = "" }: { search?: string }) => {
    if (!store.getAttachmentsByIssueId(itemId)) await store.fetchAttachments(workspaceSlug, projectId, itemId);
    const query = search.trim().toLowerCase();
    const files = (store.getAttachmentsByIssueId(itemId) ?? []).flatMap(fileWith);
    return { results: files.filter(({ name }) => name.toLowerCase().includes(query)) };
  };

  const common = {
    infinite: true as const,
    getValues: find,
    getOptionValue: (file: TFileValue) => file.id,
    getOptionLabel: (file: TFileValue) => file.name || t("common.none"),
    placeholder,
    emptyMessage: <span className="whitespace-normal">{t("pz-fields:no_files")}</span>,
    disabled,
  };
  const trigger = (
    <Select.Trigger<TFileValue>
      variant={variant}
      className={className}
      prependIcon={chosen.length > 0 || !compact ? <AttachOutline /> : undefined}
      tooltip={compact ? { heading: label } : undefined}
    >
      <span className="min-w-0 grow truncate text-start">
        <bdi>{chosen.map(({ name }) => name).join(", ") || placeholder}</bdi>
      </span>
    </Select.Trigger>
  );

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
        {isMultiple ? (
          <Select<TFileValue>
            {...common}
            multiple
            value={chosen}
            onChange={(fileIds) => {
              const files = fileIds.flatMap((fileId) => chosen.find((file) => file.id === fileId) ?? fileWith(fileId));
              onChange(files.length > 0 ? files : null);
            }}
          >
            {trigger}
          </Select>
        ) : (
          <Select<TFileValue>
            {...common}
            value={chosen[0] ?? null}
            headerItems={field.required || !chosen[0] ? undefined : [NO_FILE]}
            onChange={(fileId) => onChange(fileWith(fileId)[0] ?? null)}
          >
            {trigger}
          </Select>
        )}
        {chosen.length === 1 && (
          <OpenLink href={getFileURL(`${address}${chosen[0].id}/`) ?? ""} name={chosen[0].name} />
        )}
      </div>
    </FieldFrame>
  );
});
