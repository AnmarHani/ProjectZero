// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { LabelForm } from "./label-form";
import { labelService, type TSharedLabel } from "./label.service";
import { LabelRow } from "./row";
import { useLabels } from "./use-labels";

export function LabelsList({ departmentId }: { departmentId?: string }) {
  const { t } = useTranslation();
  const { data, error, canAdd, reload } = useLabels(departmentId);
  const [form, setForm] = useState<{ label?: TSharedLabel } | null>(null);
  const [selection, setSelection] = useState<TSharedLabel | null>(null);
  const [deleting, setDeleting] = useState(false);
  const remove = async () => {
    if (!selection || deleting) return;
    setDeleting(true);
    try {
      await labelService.remove(selection.id, selection.used > 0);
      setSelection(null);
      reload();
    } catch (reason) {
      const refusal = reason as TPzError;
      // It was unused when this dialog opened. Ask again before taking it off any items.
      if (refusal.code === "label_in_use" && typeof refusal.details.used === "number") {
        setSelection({ ...selection, used: refusal.details.used });
      } else {
        setToast({ type: "error", title: t("pz-labels:delete"), message: refusal.message || t("pz-common:try_again") });
      }
    } finally {
      setDeleting(false);
    }
  };
  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        title={t("pz-settings:pages.labels")}
        variant={departmentId ? "h6" : "h3"}
        description={departmentId ? t("pz-labels:department") : t("pz-labels:organization")}
        control={
          canAdd && (
            <Button variant="primary" size="md" stretch="auto" onClick={() => setForm({})} label={t("pz-labels:add")} />
          )
        }
      />
      {error ? (
        <div role="alert" className="flex flex-wrap items-center gap-2 text-body-sm-regular">
          {error.message || t("pz-labels:load_failed")}
          <Button variant="secondary" size="md" stretch="auto" onClick={reload} label={t("pz-labels:retry")} />
        </div>
      ) : !data ? (
        <Loader className="space-y-2">
          <Loader.Item height="44px" />
          <Loader.Item height="44px" />
          <Loader.Item height="44px" />
        </Loader>
      ) : !data.length ? (
        <EmptyStateCompact
          assetKey="label"
          title={t("pz-labels:empty")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      ) : (
        <ul className="flex flex-col gap-2">
          {data.map((label) => (
            <LabelRow key={label.id} label={label} edit={() => setForm({ label })} remove={() => setSelection(label)} />
          ))}
        </ul>
      )}
      {form && <LabelForm departmentId={departmentId} label={form.label} close={() => setForm(null)} saved={reload} />}
      {selection && (
        <ConfirmDialog
          isOpen
          isSubmitting={deleting}
          title={t("pz-labels:confirm", { name: selection.label })}
          content={selection.used ? t("pz-labels:impact", { count: selection.used }) : t("pz-labels:unused")}
          primaryButtonText={{ default: t("pz-labels:remove"), loading: t("common.deleting") }}
          handleClose={() => setSelection(null)}
          handleSubmit={remove}
        />
      )}
    </section>
  );
}
