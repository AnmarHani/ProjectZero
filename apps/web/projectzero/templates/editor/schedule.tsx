// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TPayload } from "@/projectzero/services/template.service";
import { itemsOf } from "../draft";
import type { TItem } from "../draft";
import { scheduledAfter, scheduledDays, scheduleItem } from "../draft-schedule";

type Props = {
  item: TItem;
  doc: TPayload;
  change: (edit: (now: TPayload) => TPayload) => void;
};

export function ItemSchedule(props: Props) {
  const { t } = useTranslation();
  const id = useId();
  const [open, setOpen] = useState(false);
  const current = scheduledAfter(props.item, props.doc.links);
  const close = () => {
    setOpen(false);
    document.getElementById(id)?.focus();
  };
  return (
    <div className="flex min-w-0 flex-col items-start gap-2 ps-10">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          id={id}
          variant="ghost"
          size="sm"
          stretch="auto"
          label={t("pz-templates:dependency.action")}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        />
        {current !== null && (
          <span className="text-body-xs-medium text-secondary">
            {t("pz-templates:dependency.blocker", { n: current })}
          </span>
        )}
      </div>
      {open && <ScheduleOptions {...props} close={close} />}
    </div>
  );
}

function ScheduleOptions({ doc, item, change, close }: Props & { close: () => void }) {
  const { t } = useTranslation();
  const [after, setAfter] = useState(() => scheduledAfter(item, doc.links));
  const [days, setDays] = useState(() => String(scheduledDays(item) ?? 1));
  const options = [
    { id: "start", label: t("pz-templates:dependency.plan") },
    ...itemsOf(doc)
      .filter((other) => other.n !== item.n)
      .map(({ n, title }) => ({
        id: String(n),
        label: title.trim()
          ? t("pz-templates:dependency.after", { n, title: title.trim() })
          : t("pz-templates:dependency.after_number", { n }),
      })),
  ];
  const proposal = scheduleItem(doc, item.n, after, days);
  const apply = () => {
    change((current) => {
      const next = scheduleItem(current, item.n, after, days);
      return "error" in next ? current : next.doc;
    });
    close();
  };

  return (
    <div className="flex w-full min-w-0 flex-col gap-3 rounded-md border border-subtle bg-surface-1 p-3">
      <div className="grid min-w-0 gap-3 @[560px]:grid-cols-2">
        <div className="flex min-w-0 flex-col gap-1">
          <span className="text-body-xs-medium text-secondary">{t("pz-templates:dependency.starts")}</span>
          <Select<{ id: string; label: string }>
            getValues={() => options}
            getOptionValue={(option) => option.id}
            getOptionLabel={(option) => option.label}
            value={options.find((option) => option.id === String(after ?? "start")) ?? null}
            onChange={(id) => setAfter(!id || id === "start" ? null : Number(id))}
            placeholder={t("pz-templates:dependency.starts")}
          >
            <Select.Trigger variant="select-md" className="w-full min-w-0">
              <Select.Value />
            </Select.Trigger>
          </Select>
        </div>
        <InputField
          size="md"
          orientation="vertical"
          type="text"
          dir="ltr"
          inputMode="numeric"
          label={t("pz-templates:dependency.duration")}
          value={days}
          onChange={(event) => setDays(event.target.value)}
        />
      </div>
      <div aria-live="polite" className="flex min-w-0 flex-col gap-1 text-body-xs-regular text-secondary">
        {"error" in proposal ? (
          <p className="text-danger-primary">{t(`pz-templates:dependency.errors.${proposal.error}`)}</p>
        ) : (
          <>
            <p>
              {after === null
                ? t("pz-templates:dependency.first_day")
                : t("pz-templates:dependency.blocked", { n: after })}
            </p>
            {proposal.removed !== null && <p>{t("pz-templates:dependency.removed", { n: proposal.removed })}</p>}
            {(["start", "due"] as const).map((part) => (
              <p key={part} className="flex flex-wrap items-center gap-2">
                <span className="text-body-xs-medium">{t(`pz-templates:editor.${part}`)}</span>
                {item[part] && item[part] !== proposal[part] && (
                  <del dir="ltr" className="break-all text-tertiary">
                    {item[part]}
                  </del>
                )}
                <code dir="ltr" className="break-all text-primary">
                  {proposal[part]}
                </code>
              </p>
            ))}
          </>
        )}
      </div>
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="ghost" size="sm" stretch="auto" label={t("cancel")} onClick={close} />
        <Button
          variant="primary"
          size="sm"
          stretch="auto"
          label={t("pz-templates:dependency.apply")}
          disabled={"error" in proposal}
          onClick={apply}
        />
      </div>
    </div>
  );
}
