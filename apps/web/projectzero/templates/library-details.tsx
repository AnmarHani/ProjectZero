/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { ManyButton } from "./many/launch";
import { useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { label } from "@/projectzero/i18n/label";
import { templateService } from "@/projectzero/services/template.service";
import type { TOrphan, TTemplate, TPayload } from "@/projectzero/services/template.service";
import { itemsOf, outline } from "./draft";

export function ContentsCount({ counts }: Pick<TTemplate, "counts">) {
  const { t } = useTranslation();
  const parts = (["items", "cycles", "modules", "variables", "links"] as const)
    .filter((key) => counts[key])
    .map((key) => t("pz-templates:library." + key, { count: counts[key] ?? 0 }));
  return parts.length ? <span className="text-body-xs-regular text-tertiary">{parts.join(" · ")}</span> : null;
}

export function PublishedOutline({ payload }: { payload: TPayload }) {
  const { t, currentLocale } = useTranslation();
  const rows = outline(itemsOf(payload));
  const names = new Map(payload.variables.map((v) => [v.key, label(v.name, currentLocale) || v.key]));
  return (
    <div className="flex flex-col gap-3">
      {payload.variables.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {payload.variables.map((v) => (
            <Badge
              key={v.key}
              variant="neutral"
              size="sm"
              label={names.get(v.key) + " · " + t("pz-templates:editor.type." + v.type)}
            />
          ))}
        </div>
      )}
      {rows.some(({ item }) => item.start || item.due) && (
        <p className="text-body-sm-regular text-secondary">{t("pz-templates:library.dates")}</p>
      )}
      <ol className="divide-y divide-subtle">
        {rows.map(({ item, depth }) => (
          <li
            key={item.n}
            className="py-2 text-body-sm-regular wrap-anywhere"
            style={{ paddingInlineStart: Math.min(depth, 8) * 12 }}
          >
            <bdi>
              {Array.from(item.title.matchAll(/\{\{[^{}]+\}\}|[^{}]+|[{}]/g), (match) => {
                const part = match[0];
                const name = part.startsWith("{{") && names.get(part.slice(2, -2).trim());
                return name ? (
                  <span key={match.index} className="rounded bg-surface-2 px-1 text-body-xs-medium">
                    {name}
                  </span>
                ) : (
                  part
                );
              })}
            </bdi>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** Always read the current published version, even when the viewer also owns an unpublished draft. */
export function TemplatePeek({
  template,
  href,
  viewer,
  onClose,
  onUse,
}: {
  template: TTemplate;
  href: string;
  viewer: string;
  onClose: () => void;
  onUse: () => void;
}) {
  const { t, currentLocale } = useTranslation();
  const { data, error, mutate } = useSWR(
    template.version ? ["pz-template-peek", viewer, currentLocale, template.id, template.version.number] : null,
    () => templateService.read(template.id)
  );
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>
                <bdi>{template.name.label}</bdi>
              </DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div tabIndex={0} role="region" aria-label={template.name.label} className="flex flex-col gap-3">
              {template.description.label && (
                <p className="text-secondary" dir="auto">
                  {template.description.label}
                </p>
              )}
              <ContentsCount counts={template.counts} />
              {error ? (
                <Button
                  stretch="auto"
                  variant="secondary"
                  size="sm"
                  label={t("common.retry")}
                  onClick={() => void mutate()}
                />
              ) : !template.version || data?.payload === null ? (
                <p>{t("pz-templates:version.none")}</p>
              ) : data?.payload ? (
                <PublishedOutline payload={data.payload} />
              ) : (
                <p role="status">{t("pz-templates:editor.loading")}</p>
              )}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button stretch="auto" variant="ghost" size="sm" label={t("close")} onClick={onClose} />
          <Link href={href} className="px-2 text-body-sm-medium text-link-primary hover:underline">
            {t("pz-templates:open")}
          </Link>
          {data?.payload && data.can.use && !data.hidden && <ManyButton id={template.id} onClose={onClose} />}
          {data?.payload && data.can.use && (
            <Button stretch="auto" variant="primary" size="sm" label={t("pz-templates:use.action")} onClick={onUse} />
          )}
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}

export function OrphanRow({
  row,
  refresh,
  remove,
}: {
  row: TOrphan;
  refresh: () => Promise<unknown>;
  remove: () => void;
}) {
  const { t } = useTranslation();
  const [owner, setOwner] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const give = async () => {
    if (!owner || busy) return;
    setBusy(true);
    try {
      await templateService.setOwner(row.id, owner);
      setToast({ type: "success", title: t("pz-templates:library.given") });
      await refresh();
    } catch {
      setToast({ type: "error", title: t("pz-templates:not_changed") });
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className="flex flex-wrap items-center gap-3 border-b border-subtle py-3">
      <div className="flex min-w-40 flex-1 flex-col gap-1">
        <bdi className="text-body-sm-medium wrap-anywhere">{row.name.label}</bdi>
        <span className="text-body-xs-regular text-secondary">
          {t("pz-templates:kind." + row.kind)} · {row.owner?.display_name || t("pz-templates:left")}
        </span>
      </div>
      <div className="w-52 max-w-full">
        <MemberSelect
          variant="select-lg"
          value={owner}
          disabled={busy}
          placeholder={t("pz-templates:library.new_owner")}
          onChange={setOwner}
        />
      </div>
      <Button
        stretch="auto"
        variant="secondary"
        size="sm"
        disabled={!owner || busy}
        label={t("pz-templates:library.give")}
        onClick={() => void give()}
      />
      <Button
        stretch="auto"
        variant="ghost"
        size="sm"
        disabled={busy}
        label={t("common.actions.delete")}
        onClick={remove}
      />
    </li>
  );
}
