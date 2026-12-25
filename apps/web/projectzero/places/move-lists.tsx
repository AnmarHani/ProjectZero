// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import type { TMovePreview } from "@/projectzero/services/place.service";

import { moveRecipients } from "./tree";

const groups = [
  ["gain", "text-success-primary"],
  ["lose", "text-danger-primary"],
  ["keep", "text-primary"],
] as const;

export function MoveLists({ preview }: { preview: TMovePreview }) {
  const { t } = useTranslation();
  if (!preview.gain_people && !preview.lose_people) {
    return <p className="rounded-md border border-subtle p-3 text-body-sm-regular">{t("pz-places:move.unchanged")}</p>;
  }
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {groups.map(([key, color]) => (
        <section key={key} data-move-group={key} className="min-w-0 rounded-md border border-subtle">
          <h3
            className={`flex items-center justify-between gap-2 border-b border-subtle px-3 py-2 text-body-sm-medium ${color}`}
          >
            {t("pz-places:move." + key)}
            <span className="rounded bg-surface-2 px-1.5 tabular-nums">{preview[`${key}_people` as const]}</span>
          </h3>
          <ul className="divide-y divide-subtle px-3">
            {moveRecipients(preview[key]).map(({ who, grants, key: recipient }) => (
              <li key={recipient} className="py-2 text-body-xs-regular wrap-anywhere text-secondary">
                <p className="text-body-sm-medium text-primary">
                  <bdi>{who.label}</bdi>
                </p>
                {who.kind !== "person" && <p>{t("pz-places:move." + who.kind, { count: who.people })}</p>}
                {grants.map(({ role, source }) => (
                  <p key={JSON.stringify([role, source])}>
                    <bdi>{role.name}</bdi> · {t("pz-places:move.from", { name: source.place })}
                  </p>
                ))}
              </li>
            ))}
          </ul>
          {preview[key].length === 0 && (
            <p className="px-3 py-2 text-body-xs-regular text-secondary">
              {t(preview[`${key}_people` as const] ? "pz-places:move.private" : "pz-places:move.none")}
            </p>
          )}
        </section>
      ))}
    </div>
  );
}

export function MoveLabels({ labels, folder }: { labels: NonNullable<TMovePreview["labels"]>; folder: boolean }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-2">
      {(["stay", "go", "arrive"] as const).map(
        (kind) =>
          labels[kind].length > 0 && (
            <section key={kind} className="rounded-md border border-subtle p-3">
              <h3 className="text-body-sm-medium">{t("pz-places:move.labels." + kind)}</h3>
              <ul className="mt-1 flex flex-wrap gap-1">
                {labels[kind].map(({ id, project, label }) => (
                  <li
                    key={project.id + id}
                    className="max-w-full rounded bg-surface-2 px-2 py-1 text-body-xs-regular wrap-anywhere"
                  >
                    {folder && (
                      <>
                        <bdi>{project.label}</bdi> ·{" "}
                      </>
                    )}
                    <bdi>{label}</bdi>
                  </li>
                ))}
              </ul>
            </section>
          )
      )}
    </div>
  );
}
