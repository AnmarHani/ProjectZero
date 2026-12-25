// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { calendarService, type Person } from "./calendar.service";
import { CalendarDialog, PickPerson, useAction } from "./dialogs";

type Props = { viewers: Person[]; owners: Person[]; onClose: () => void; refresh: () => Promise<unknown> };

export function ShareDialog({ viewers, owners, onClose, refresh }: Props) {
  const { t } = useTranslation();
  const [pending, setPending] = useState<Person | null>(null);
  const { run, busy, error, setError } = useAction();
  const change = (person: Person, grant: boolean) =>
    void run(async () => {
      await calendarService.share(person.id, grant);
      setPending(null);
      await refresh();
    });
  return (
    <CalendarDialog title={t("pz-calendar:share")} onClose={onClose} busy={busy} error={error}>
      <p>{t("pz-calendar:scope")}</p>
      {pending ? (
        <div className="flex flex-col gap-3 rounded-md border border-subtle bg-layer-2 p-3">
          <p className="text-body-sm-medium text-primary">
            {t("pz-calendar:confirm_share", { name: `\u2068${pending.name}\u2069` })}
          </p>
          <div className="flex flex-wrap justify-end gap-2">
            <Button
              variant="secondary"
              stretch="auto"
              size="md"
              disabled={busy}
              onClick={() => {
                setPending(null);
                setError("");
              }}
              label={t("common.cancel")}
            />
            <Button
              variant="primary"
              stretch="auto"
              size="md"
              loading={busy}
              onClick={() => change(pending, true)}
              label={t("pz-calendar:grant")}
            />
          </div>
        </div>
      ) : (
        <PickPerson label={t("pz-calendar:choose_viewer")} disabled={busy} exclude={viewers} choose={setPending} />
      )}
      <section>
        <h3 className="mb-1 text-body-sm-medium text-primary">{t("pz-calendar:viewers")}</h3>
        {!viewers.length && <p>{t("pz-calendar:no_viewers")}</p>}
        {viewers.map((p) => (
          <div key={p.id} className="flex items-center justify-between gap-3 border-b border-subtle py-2">
            <bdi>{p.name}</bdi>
            <Button
              variant="danger-outline"
              stretch="auto"
              size="md"
              label={t("pz-calendar:revoke")}
              aria-label={t("pz-calendar:revoke_person", { name: p.name })}
              disabled={busy}
              onClick={() => change(p, false)}
            />
          </div>
        ))}
      </section>
      {owners.length > 0 && (
        <section>
          <h3 className="mb-1 text-body-sm-medium text-primary">{t("pz-calendar:tabs.shared")}</h3>
          {owners.map((p) => (
            <p key={p.id}>
              <bdi>{p.name}</bdi>
            </p>
          ))}
        </section>
      )}
    </CalendarDialog>
  );
}
