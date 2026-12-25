// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import Link from "next/link";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import type { TApprovalQueue } from "./ask";

/** The queue is a snapshot. Only a fresh, signed proposal can be confirmed. */
export function ApprovalQueue({ queue, active }: { queue: TApprovalQueue; active: boolean }) {
  const { assistant } = useProjectZero();
  const { t } = useTranslation();
  const [selected, setSelected] = useState<string[]>([]);
  const question = t("pz-assistant:example.approvals");
  if (!active)
    return (
      <p>
        {t("pz-assistant:approvals.waiting")} ({queue.rows.length})
      </p>
    );
  return (
    <section className="flex flex-col gap-2" data-approval-queue>
      <p role="status" className="text-body-sm-medium text-primary">
        {t(
          queue.clarify
            ? "pz-assistant:approvals.clarify"
            : queue.rows.length
              ? "pz-assistant:approvals.waiting"
              : "pz-assistant:approvals.empty"
        )}
      </p>
      {queue.rows.length > 0 && (
        <ul className="divide-y divide-subtle rounded-md border border-subtle">
          {queue.rows.map(({ id, ref, title, step, link }) => (
            <li key={id} className="flex items-start gap-2 px-2 py-1.5">
              <label className="flex min-h-8 min-w-0 flex-1 cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={selected.includes(ref)}
                  onChange={() =>
                    setSelected((prev) => (prev.includes(ref) ? prev.filter((code) => code !== ref) : [...prev, ref]))
                  }
                  className="size-4 shrink-0"
                />
                <span className="wrap-anywhere">
                  <bdi className="text-body-xs-medium text-primary" dir="ltr">
                    {ref}
                  </bdi>{" "}
                  <bdi>{title}</bdi>
                  <span dir="auto" className="block">
                    {step}
                  </span>
                </span>
              </label>
              <Link
                href={link}
                className="inline-flex min-h-8 shrink-0 items-center text-link-primary underline"
                onClick={() => assistant.close()}
              >
                {t("pz-assistant:open_page")}
              </Link>
            </li>
          ))}
        </ul>
      )}
      {queue.more && <p>{t("pz-assistant:approvals.more")}</p>}
      <div className="flex flex-wrap gap-1">
        {queue.rows.length > 0 && (
          <Button
            data-review-approvals
            label={t("pz-assistant:approvals.review")}
            size="md"
            variant="primary"
            stretch="auto"
            disabled={!selected.length}
            onClick={() => assistant.ask(t("pz-assistant:approvals.command", { refs: selected.join(", ") }), "do")}
          />
        )}
        <Button
          label={t("pz-assistant:approvals.reload")}
          size="md"
          variant="ghost"
          stretch="auto"
          onClick={() => assistant.ask(question)}
        />
      </div>
    </section>
  );
}
