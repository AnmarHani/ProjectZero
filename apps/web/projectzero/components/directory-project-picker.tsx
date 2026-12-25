// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { useTree } from "@/projectzero/places/use-tree";
import type { TNode } from "@/projectzero/services/place.service";

type Choice = { id: string; label: string };
const all = "all";

export function DirectoryProjectPicker({
  value,
  onChange,
  projectIds,
  requiredLabel,
  disabled,
}: {
  value: string | null;
  onChange: (id: string | null) => void;
  projectIds?: ReadonlySet<string>;
  /** Use the picker as a required destination instead of an optional directory filter. */
  requiredLabel?: string;
  disabled?: boolean;
}) {
  const { t, currentLocale } = useTranslation();
  const { tree } = useTree();
  const options: Choice[] = [];
  const collect = (nodes: TNode[]) => {
    for (const node of nodes) {
      if ((node.kind === "project" || node.kind === "list") && (!projectIds || projectIds.has(node.id))) {
        options.push({ id: node.id, label: node.label });
      }
      if (node.children) collect(node.children);
    }
  };
  if (tree) {
    collect(tree.projects);
    tree.departments.forEach(({ children }) => collect(children));
  }
  options.sort((a, b) => a.label.localeCompare(b.label, currentLocale));
  const label = requiredLabel ?? t("pz-dashboards:directory.all_projects");
  if (!requiredLabel) options.unshift({ id: all, label });
  return (
    <Select<Choice>
      disabled={disabled}
      value={options.find((item) => item.id === (value || all)) ?? null}
      getValues={() => options}
      getOptionValue={(item) => item.id}
      getOptionLabel={(item) => item.label}
      onChange={(id) => onChange(id === all ? null : id)}
      placeholder={label}
      pinSelected={false}
    >
      <Select.Trigger variant={requiredLabel ? "select-lg" : "select-md"} className="w-full min-w-0" aria-label={label}>
        <Select.Value placeholder={value ? t("pz-dashboards:editor.unavailable_location") : label} />
      </Select.Trigger>
    </Select>
  );
}
