// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useRef } from "react";
import { useParams } from "next/navigation";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TItemValue } from "@/projectzero/fields/types";
import { ProjectService } from "@/services/project";

const projectService = new ProjectService();
const empty: TItemValue = { id: "", ref: "", name: "", project_id: "" };

type Props = { projectId: string; value: TItemValue | null; onChange: (item: TItemValue | null) => void };

export function SamplePicker({ projectId, value, onChange }: Props) {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const items = useRef(new Map<string, TItemValue>());
  const find = async ({ search = "" }: { search?: string }) => {
    if (!workspaceSlug) return { results: [] };
    const found = await projectService.projectIssuesSearch(workspaceSlug, projectId, {
      search,
      workspace_search: false,
    });
    const results = found
      .filter((item) => item.project_id === projectId)
      .map((item) => ({
        id: item.id,
        name: item.name,
        ref: `${item.project__identifier}-${item.sequence_id}`,
        project_id: item.project_id,
      }));
    for (const item of results) items.current.set(item.id, item);
    return { results };
  };

  const placeholder = t("pz-fields:choose_item");
  const title = t("pz-field-settings:formula.try");
  return (
    <div role="group" aria-label={title} className="flex min-w-0 flex-col gap-1.5">
      <span className="text-body-xs-medium text-primary">{title}</span>
      <Select<TItemValue>
        infinite
        getValues={find}
        value={value}
        getOptionValue={(item) => item.id}
        getOptionLabel={(item) => item.name || t("common.none")}
        getOptionIcon={(item) => item.ref && <bdi dir="ltr">{item.ref}</bdi>}
        headerItems={value ? [empty] : undefined}
        pinSelected={false}
        onChange={(id) => onChange(items.current.get(id) ?? null)}
        placeholder={placeholder}
        emptyMessage={t("pz-fields:no_items")}
      >
        <Select.Trigger<TItemValue> variant="select-lg" className="min-h-8 w-full">
          <span className="min-w-0 grow truncate text-start">
            <span className="sr-only">{title} </span>
            {value && (
              <bdi dir="ltr" className="text-tertiary">
                {value.ref}{" "}
              </bdi>
            )}
            <bdi>{value?.name ?? placeholder}</bdi>
          </span>
        </Select.Trigger>
      </Select>
    </div>
  );
}
