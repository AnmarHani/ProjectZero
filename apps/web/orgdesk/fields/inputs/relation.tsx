// SPDX-License-Identifier: AGPL-3.0-only

import { useRef } from "react";
import { useParams } from "next/navigation";
import { LockOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ProjectService } from "@/services/project";
import type { TItemValue } from "../types";
import { FieldFrame, OpenLink, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

const projectService = new ProjectService();

const NO_ITEM: TItemValue = { id: "", ref: "", name: "", project_id: "" };

/** Another work item, found with Plane's own search in every project of the person. Plane's search windows are made for
 * a parent or for several items at once. */
export function RelationInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description, projectId, itemId } = props;
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const found = useRef<TItemValue[]>([]);
  const { variant, className } = pickerLook(compact);

  const isPrivate = !!value && typeof value === "object" && "private" in value;
  const chosen = value && typeof value === "object" && "ref" in value ? value : null;
  const placeholder = t(compact ? "common.none" : "od-fields:choose_item");

  const find = async ({ search = "" }: { search?: string }) => {
    if (!workspaceSlug || !projectId) return { results: [] };
    const items = await projectService.projectIssuesSearch(workspaceSlug, projectId, {
      search,
      workspace_search: true,
    });
    found.current = items
      .filter((item) => item.id !== itemId)
      .map((item) => ({
        id: item.id,
        ref: `${item.project__identifier}-${item.sequence_id}`,
        name: item.name,
        project_id: item.project_id,
      }));
    return { results: found.current };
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
        <Select<TItemValue>
          infinite
          value={isPrivate ? { ...NO_ITEM, id: "private", name: t("od-fields:private") } : chosen}
          getValues={find}
          getOptionValue={(item) => item.id}
          getOptionLabel={(item) => item.name || t("common.none")}
          getOptionIcon={(item) => item.ref && <ItemCode code={item.ref} />}
          headerItems={field.required || !value ? undefined : [NO_ITEM]}
          pinSelected={false}
          onChange={(chosenId) => onChange(found.current.find((item) => item.id === chosenId) ?? null)}
          placeholder={placeholder}
          emptyMessage={t("od-fields:no_items")}
          disabled={disabled}
        >
          <Select.Trigger<TItemValue>
            variant={variant}
            className={className}
            prependIcon={isPrivate ? <LockOutline /> : undefined}
            tooltip={compact ? { heading: label } : undefined}
          >
            {/* The panel of a work item has room for little more than the code in one line. */}
            <span
              className={cn(
                "min-w-0 grow text-start",
                compact === true ? "line-clamp-2 whitespace-normal" : "truncate"
              )}
            >
              {chosen && <ItemCode code={chosen.ref} />}{" "}
              <bdi>{isPrivate ? t("od-fields:private") : (chosen?.name ?? placeholder)}</bdi>
            </span>
          </Select.Trigger>
        </Select>
        {chosen && <OpenLink href={`/${workspaceSlug}/browse/${chosen.ref}/`} name={chosen.ref} />}
      </div>
    </FieldFrame>
  );
}

const ItemCode = ({ code }: { code: string }) => (
  <bdi dir="ltr" className="shrink-0 whitespace-nowrap text-tertiary">
    {code}
  </bdi>
);
