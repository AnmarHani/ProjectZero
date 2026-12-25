// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { ProjectStateLoader } from "@/components/project-states/loader";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { SelectField } from "@makeplane/propel/components/select-field";
import { StatusDialog } from "./dialog";
import { useStatusSets } from "./hooks";
import { completeMapping } from "./status-order";
import { statusSetService } from "./status-set.service";
import type { TProjectStatusSet, TStatusPreview } from "./status-set.service";

export function UseAnotherSet({
  project,
  current,
  close,
  changed,
}: {
  project: string;
  current: string;
  close: () => void;
  changed: (next: TProjectStatusSet) => Promise<unknown>;
}) {
  const { t } = useTranslation();
  const { data, error, mutate } = useStatusSets({ project });
  const [selected, setSelected] = useState("");
  const [preview, setPreview] = useState<TStatusPreview>();
  const [choices, setChoices] = useState<Record<string, string>>({});
  const [stale, setStale] = useState(false);
  const offers = data?.filter(({ id }) => id !== current);
  const target = offers?.find(({ id }) => id === selected);
  const mapping = preview && completeMapping(preview, choices);

  const confirm = async () => {
    if (!target) return;
    if (!preview) {
      setPreview(await statusSetService.preview(project, target.id));
      return;
    }
    if (!mapping) return;
    try {
      const next = await statusSetService.useSet(project, target.id, preview.token, mapping);
      await changed(next);
      close();
    } catch (failure) {
      const reason = failure as TPzError;
      if (reason.code !== "preview_changed") throw failure;
      const details = reason.details;
      setPreview(
        typeof details.token === "string" && Array.isArray(details.map)
          ? { token: details.token, map: details.map as TStatusPreview["map"] }
          : await statusSetService.preview(project, target.id)
      );
      setChoices({});
      setStale(true);
      void mutate();
    }
  };

  return (
    <StatusDialog
      title={t("pz-statuses:use_another")}
      label={t(preview ? "pz-statuses:use_set" : "pz-statuses:review_mapping")}
      close={close}
      save={confirm}
      disabled={!target || (!!preview && !mapping)}
    >
      {error && !data && <CouldNotLoad title={t("pz-statuses:could_not_load")} retry={mutate} />}
      {!error && !data && <ProjectStateLoader />}
      {offers && !offers.length && <p>{t("pz-statuses:no_other_sets")}</p>}
      {!!offers?.length && (
        <SelectField
          size="lg"
          label={t("pz-statuses:select_set")}
          placeholder={t("pz-statuses:choose_set")}
          value={selected || null}
          onValueChange={(set) => {
            setSelected(set ?? "");
            setPreview(undefined);
            setChoices({});
            setStale(false);
          }}
          options={offers.map((set) => ({ value: set.id, label: set.label, secondaryText: set.scope.label }))}
        />
      )}
      {stale && (
        <p role="status" className="text-body-sm-regular text-secondary">
          {t("pz-statuses:review_again")}
        </p>
      )}
      {preview && target && (
        <div>
          <p className="mb-2 text-body-xs-regular text-secondary">{t("pz-statuses:mapping_help")}</p>
          <ul className="space-y-2">
            {preview.map.map(({ from, to, items }) => (
              <li key={from.id} className="grid gap-2 rounded-md border border-subtle p-2 sm:grid-cols-2">
                <div>
                  <div className="flex items-center gap-2 text-body-sm-medium">
                    <StateGroupIcon stateGroup={from.group} />
                    <bdi>{from.label}</bdi>
                  </div>
                  <p className="text-body-xs-regular text-secondary">{t("pz-statuses:items", { count: items })}</p>
                </div>
                {to ? (
                  <div className="flex items-center gap-2 text-body-sm-regular">
                    <StateGroupIcon stateGroup={to.group} />
                    <bdi>{to.label}</bdi>
                  </div>
                ) : (
                  <SelectField
                    size="md"
                    width="fit"
                    aria-label={t("pz-statuses:map_status", { status: from.label })}
                    placeholder={t("pz-statuses:choose_status")}
                    value={choices[from.id] || null}
                    onValueChange={(status) => setChoices({ ...choices, [from.id]: status ?? "" })}
                    options={target.statuses.map((status) => ({ value: status.id, label: status.label }))}
                  />
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </StatusDialog>
  );
}
