// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { partition } from "lodash-es";
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import type { TField } from "@/projectzero/fields/types";
import { useFieldList, useReloadFields } from "@/projectzero/fields/use-fields";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { fieldService } from "@/projectzero/services/field.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { DeleteFieldDialog } from "./delete-dialog";
import type { TFieldInUse } from "./delete-dialog";
import { FieldDialog } from "./field-dialog";
import { DeletedFields, FieldList } from "./field-list";

/** The custom fields of a project and those of the whole organization, which every project has too. */
export function FieldSettings({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const { data, error, mutate } = useFieldList({ project: projectId }, true);
  const { fieldValues } = useProjectZero();
  const reload = useReloadFields();
  /** "new", or the one that is changed. */
  const [open, setOpen] = useState<TField | "new" | null>(null);
  const [inUse, setInUse] = useState<TFieldInUse | null>(null);

  const canShare = !!data?.can_manage.organization;
  const canChange = ({ scope }: TField) => scope.kind !== "organization" || canShare;
  const [deleted, fields] = partition(data?.results, ({ hidden_at }) => hidden_at !== null);

  const tell = (action: "delete" | "restore", refusal: TPzError) =>
    setToast({
      type: "error",
      title: t(`pz-field-settings:${action}.failed`),
      message: refusal.message || t("pz-common:try_again"),
    });

  const remove = async (field: TField, isConfirmed = false) => {
    try {
      await fieldService.remove(field.id, isConfirmed);
      await reload();
    } catch (refusal) {
      const { code, details } = refusal as TPzError;
      if (code === "field_has_values") setInUse({ field, count: Number(details.count) });
      else tell("delete", refusal as TPzError);
    }
  };
  const restore = async (field: TField) => {
    try {
      await fieldService.restore(field.id);
      await reload();
    } catch (refusal) {
      tell("restore", refusal as TPzError);
    }
  };

  return (
    <div className="flex flex-col gap-y-6">
      <SettingsHeading
        title={t("pz-field-settings:title")}
        description={t("pz-field-settings:about")}
        control={
          data && (
            <Button
              variant="primary"
              size="lg"
              stretch="auto"
              label={t("pz-field-settings:add")}
              onClick={() => setOpen("new")}
            />
          )
        }
      />
      {!data && error ? (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-field-settings:could_not_load")}
          description={error.message || t("pz-common:try_again")}
          rootClassName="py-20"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      ) : data && fields.length === 0 ? (
        <EmptyStateCompact
          assetKey="work-item"
          title={t("pz-field-settings:empty.title")}
          description={t("pz-field-settings:empty.text")}
          rootClassName="py-20"
        />
      ) : (
        <FieldList
          fields={data && fields}
          canChange={canChange}
          onEdit={setOpen}
          onDelete={(field) => void remove(field)}
        />
      )}
      {deleted.length > 0 && (
        <section className="flex flex-col gap-y-3">
          <SettingsHeading
            variant="h6"
            title={t("pz-field-settings:deleted.title")}
            description={t("pz-field-settings:deleted.about")}
          />
          <DeletedFields fields={deleted} canChange={canChange} onRestore={restore} />
        </section>
      )}
      {open && (
        <FieldDialog
          projectId={projectId}
          field={open === "new" ? null : open}
          canShare={canShare}
          onSaved={() => {
            fieldValues.invalidate();
            return reload();
          }}
          onClose={() => setOpen(null)}
        />
      )}
      <DeleteFieldDialog inUse={inUse} onConfirm={(field) => remove(field, true)} onClose={() => setInUse(null)} />
    </div>
  );
}
