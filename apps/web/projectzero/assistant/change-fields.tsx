// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { observer } from "mobx-react";
import Link from "next/link";
import { Banner } from "@makeplane/propel/components/banner";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { LabelSelect as SelectLabels } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useCycle } from "@/hooks/store/use-cycle";
import { useLabel } from "@/hooks/store/use-label";
import { useMember } from "@/hooks/store/use-member";
import { useModule } from "@/hooks/store/use-module";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { labelSearchText } from "@/projectzero/i18n/state-name";
import { useAccess } from "@/projectzero/store/use-access";
import { placeOf, valueOf } from "./confirm";
import type { TRow } from "./confirm";

type Change = (name: string, value: unknown) => void;

/** Stay within the assistant's scope. The regular project label picker can also create labels. */
export const PlanLabels = observer(function PlanLabels({
  projectId,
  value,
  onChange,
  disabled,
  className,
}: {
  projectId: string | null;
  value: string[];
  onChange: (ids: string[]) => void;
  disabled: boolean;
  className: string;
}) {
  const { t } = useTranslation();
  const { getProjectLabels, getLabelById } = useLabel();
  const options = projectId ? (getProjectLabels(projectId) ?? []) : [];
  return (
    <SelectLabels
      variant="pill-md"
      disabled={disabled}
      className={className}
      value={value.map((id) => getLabelById(id) ?? { id, name: t("pz-assistant:change.unavailable"), color: "" })}
      onChange={onChange}
      placeholder={t("pz-assistant:window.no_labels")}
      getValues={async ({ search }) => ({
        results: options.filter(
          (option) => !search || labelSearchText(option).toLocaleLowerCase().includes(search.toLocaleLowerCase())
        ),
        next_page_results: false,
      })}
    />
  );
});

export function CommentField({ row, locked, onChange }: { row: TRow; locked: boolean; onChange: Change }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-2">
      <bdi className="text-body-sm-medium wrap-anywhere text-primary">{row.action.thing?.title}</bdi>
      {row.action.marks.some(({ code }) => code === "cut") && !("text" in row.changes) && (
        <p role="status" className="text-body-xs-regular text-secondary">
          {t("pz-assistant:summary.cut")}
        </p>
      )}
      <TextAreaField
        rows={5}
        maxRows={14}
        autoResize
        size="lg"
        maxLength={2000}
        data-assistant-comment
        label={t("pz-assistant:summary.comment")}
        dir="auto"
        disabled={locked}
        value={String(valueOf(row, "text") ?? "")}
        onChange={(event) => onChange("text", event.target.value)}
      />
    </div>
  );
}

export function MoveTask({ row, locked, onChange }: { row: TRow; locked: boolean; onChange: Change }) {
  const { t } = useTranslation();
  const { can } = useAccess();
  return (
    <div className="flex flex-col gap-2">
      <bdi className="text-body-sm-medium wrap-anywhere text-primary">{row.action.thing?.title}</bdi>
      <ProjectSelect
        variant="select-lg"
        value={placeOf(row)}
        disabled={locked}
        placeholder={t("pz-assistant:change.destination")}
        filterOption={(project) => can("project.items.write", { project }) && can("project.read", { project })}
        onChange={(value) => onChange("project_id", value)}
      />
      <div role="status">
        {row.moveReaders ? (
          <Banner
            placement="inline"
            variant="warning"
            title={t("pz-assistant:change.visible", { count: row.moveReaders })}
            description={t("pz-personal:move.for_good")}
          />
        ) : (
          <p className="text-body-xs-regular text-secondary">
            {t(placeOf(row) ? "pz-assistant:window.members_unavailable" : "pz-assistant:change.destination")}
          </p>
        )}
      </div>
    </div>
  );
}

/** Display a parent as its earlier plan row or as an ordinary, permission-checked issue link. */
export const ParentItem = observer(function ParentItem({ row }: { row: TRow }) {
  const { currentWorkspace } = useWorkspace();
  const { t } = useTranslation();
  const parent = valueOf(row, "parent");
  if (!parent || typeof parent !== "string") return null;
  if (/^s\d+$/.test(parent))
    return (
      <p className="text-body-xs-regular text-secondary">
        {t("pz-assistant:change.parent_action", { n: Number(parent.slice(1)) })}
      </p>
    );
  const project = placeOf(row);
  if (!currentWorkspace || !project) return null;
  return (
    <Link
      href={`/${currentWorkspace.slug}/projects/${project}/issues/${parent}/`}
      className="text-body-xs-medium text-link-primary"
    >
      {t("pz-assistant:change.parent")}
    </Link>
  );
});

/** The signed old values, or the latest values returned when something changed during review. */
export const Before = observer(function Before({ row }: { row: TRow }) {
  const { t, currentLocale } = useTranslation();
  const { getLabelById } = useLabel();
  const { getCycleById } = useCycle();
  const { getModuleById } = useModule();
  const { getUserDetails } = useMember();
  const { getStateById } = useProjectState();
  const name = (field: string, id: string) => {
    switch (field) {
      case "assignee_ids":
        return getUserDetails(id)?.display_name;
      case "label_ids":
        return getLabelById(id)?.name;
      case "state_id":
        return getStateById(id)?.name;
      case "cycle_id":
        return getCycleById(id)?.name;
      case "module_ids":
        return getModuleById(id)?.name;
      case "priority":
        return t(id);
      case "done":
        return t(id === "true" ? "pz-assistant:window.finished" : "pz-assistant:change.open");
      case "parent":
        return t("pz-assistant:change.previous_parent");
      default:
        return id;
    }
  };
  const current = row.result?.state === "changed" ? row.result.now : {};
  const values = Object.entries({ ...row.action.before, ...current }).flatMap(([field, value]) => {
    if (!(field in row.action.fields) || field === "item_id" || field === "task_id") return [];
    const present = value == null ? [] : Array.isArray(value) ? value : [value];
    return present.map((one) => name(field, String(one)) || t("pz-assistant:change.unavailable"));
  });
  if (!values.length) return null;
  return (
    <p className="text-caption-md-regular wrap-anywhere text-secondary">
      {t(row.result?.state === "changed" ? "pz-assistant:change.now" : "pz-assistant:change.before")}{" "}
      <del>
        <bdi>{new Intl.ListFormat(currentLocale).format(values)}</bdi>
      </del>
    </p>
  );
});
