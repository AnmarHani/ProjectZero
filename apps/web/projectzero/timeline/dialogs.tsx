// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { SelectField } from "@makeplane/propel/components/select-field";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { DayField } from "@/projectzero/components/day-field";
import { SearchSelect } from "@/projectzero/components/search-select";
import { intervalText } from "./interval";
import { dates, type Edge, type LinkType, type Task } from "./model";
import type { Move, Impact } from "./service";

type Props = {
  busy: boolean;
  error: string;
  close: () => void;
  task: Task;
  rows: Task[];
  writable: Set<string>;
  edges: Edge[];
  move: (data: Move) => void;
  link: (edge: Edge, remove?: boolean) => void;
  impact?: Impact;
  commit: (cascade?: string) => void;
};
const caption = "min-w-0 text-body-xs-medium text-secondary";

export function ScheduleDialog(props: Props) {
  const { busy, error, close, task, impact, commit } = props;
  const { t, currentLocale } = useTranslation();
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && close()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t(impact ? "pz-timeline:review" : "pz-timeline:schedule")}</DialogTitle>
              <DialogDescription>
                <bdi>{impact ? t("pz-timeline:impact") : task.name}</bdi>
              </DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            {impact ? (
              <ul className="divide-y divide-subtle">
                {impact.changes.map((change) => (
                  <li key={change.id} className="flex flex-wrap justify-between gap-1 py-2 text-body-sm-regular">
                    <bdi className="wrap-anywhere">{change.name}</bdi>
                    <span className="text-secondary tabular-nums">{intervalText(change, currentLocale)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <Edit {...props} />
            )}
            {error && (
              <p role="alert" className="mt-3 text-body-sm-medium text-danger-primary">
                {error}
              </p>
            )}
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button
            label={t("common.cancel")}
            size="md"
            variant="secondary"
            stretch="auto"
            disabled={busy}
            onClick={close}
          />
          {impact && (
            <Button
              data-move-only
              label={t("pz-timeline:only")}
              variant="secondary"
              size="md"
              stretch="auto"
              disabled={busy}
              onClick={() => commit()}
            />
          )}
          {impact?.cascade && (
            <Button
              data-move-all
              label={t("pz-timeline:all")}
              variant="primary"
              size="md"
              stretch="auto"
              disabled={busy}
              onClick={() => commit(impact.cascade ?? undefined)}
            />
          )}
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}

function Edit({ task, rows, writable, edges, move, link, busy }: Props) {
  const { t } = useTranslation();
  const [previous] = useState(() => dates(task));
  const [start, setStart] = useState(previous.start_date ?? "");
  const [end, setEnd] = useState(previous.target_date ?? "");
  const [to, setTo] = useState("");
  const [type, setType] = useState<LinkType>("FS");
  const [delay, setDelay] = useState("0");
  const invalid = !!start && !!end && start > end;
  const changed = start !== (previous.start_date ?? "") || end !== (previous.target_date ?? "");
  const related = edges.filter((edge) => edge.from === task.id || edge.to === task.id);
  const targets = rows.filter(
    (row) => row.id !== task.id && writable.has(row.id) && !related.some((edge) => edge.to === row.id)
  );
  const editable = writable.has(task.id);
  return (
    <fieldset disabled={busy} className="flex min-w-0 flex-col gap-5">
      {editable && (
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (!invalid && changed)
              move({ id: task.id, previous, start_date: start || null, target_date: end || null });
          }}
        >
          <div className="grid grid-cols-2 gap-3">
            <DayField label={t("pz-timeline:start")} value={start} onChange={setStart} max={end} />
            <DayField label={t("pz-timeline:end")} value={end} onChange={setEnd} min={start} />
          </div>
          {invalid && (
            <p role="alert" className="text-body-xs-regular text-danger-primary">
              {t("pz-timeline:invalid")}
            </p>
          )}
          <Button
            data-save-dates
            type="submit"
            disabled={invalid || !changed || busy}
            variant="primary"
            label={t("pz-timeline:save")}
            size="md"
            stretch="auto"
          />
        </form>
      )}
      <section className="flex flex-col gap-3 border-t border-subtle pt-4">
        <h3 className="text-body-md-medium">{t("pz-timeline:dependencies")}</h3>
        {related.map((edge) => {
          const outgoing = edge.from === task.id;
          const other = outgoing ? edge.to : edge.from;
          const name = rows.find((row) => row.id === other)?.name ?? t("pz-timeline:private");
          return (
            <div className="flex items-center gap-2 text-body-xs-regular" key={String(edge.from) + edge.to}>
              <div className="min-w-0 flex-1 wrap-anywhere">
                {t(outgoing ? "pz-timeline:blocks" : "pz-timeline:after", { name })}
                <div className="text-tertiary">
                  {t(`pz-timeline:types.${edge.type}`)} · {t("pz-timeline:days", { count: edge.delay })}
                </div>
              </div>
              {editable && other && writable.has(other) && (
                <Button
                  disabled={busy || changed}
                  size="sm"
                  stretch="auto"
                  variant="secondary"
                  label={t("pz-timeline:remove")}
                  onClick={() => link(edge, true)}
                />
              )}
            </div>
          );
        })}
        {editable && targets.length > 0 ? (
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (!changed && targets.some((row) => row.id === to))
                link({ from: task.id, to, type, delay: Number(delay) });
            }}
          >
            <SearchSelect
              label={t("pz-timeline:target")}
              placeholder={t("pz-timeline:choose")}
              value={to}
              onChange={setTo}
              options={targets.map((row) => ({ value: row.id, label: row.name }))}
            />
            <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,1fr)] gap-3">
              <SelectField<LinkType>
                size="lg"
                width="fit"
                label={t("pz-timeline:type")}
                value={type}
                onValueChange={(next) => next && setType(next)}
                options={(["FS", "SS", "FF", "SF"] as const).map((key) => ({
                  value: key,
                  label: t(`pz-timeline:types.${key}`),
                }))}
              />
              <InputField
                size="lg"
                orientation="vertical"
                type="number"
                dir="ltr"
                required
                min={0}
                max={3650}
                label={t("pz-timeline:delay")}
                value={delay}
                onChange={(event) => setDelay(event.target.value)}
              />
            </div>
            <p className="text-body-xs-regular text-tertiary">
              {t(changed ? "pz-timeline:save_first" : "pz-timeline:no_shift")}
            </p>
            <Button
              data-save-link
              type="submit"
              disabled={busy || !to || changed}
              size="md"
              variant="secondary"
              stretch="auto"
              label={t("pz-timeline:add")}
            />
          </form>
        ) : (
          !related.length && <p className={caption}>{t("pz-timeline:no_targets")}</p>
        )}
      </section>
    </fieldset>
  );
}
