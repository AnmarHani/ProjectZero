// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useRef, useState, type ReactNode } from "react";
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
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { calendarService, type Person } from "./calendar.service";

export function useAction() {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(action: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (problem) {
      setError((problem as TPzError).message || t("pz-common:try_again"));
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, setError, run };
}

type Props = {
  title: string;
  children: ReactNode;
  onClose: () => void;
  actions?: ReactNode;
  busy: boolean;
  error: string;
  onSubmit?: () => void;
};

export function CalendarDialog({ title, children, actions, busy, error, onClose, onSubmit }: Props) {
  const { t } = useTranslation();
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="md">
        <form
          className="flex min-h-0 flex-1 flex-col"
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit?.();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>
                  <bdi className="wrap-anywhere">{title}</bdi>
                </DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex min-w-0 flex-col gap-4 pb-2 text-body-sm-regular wrap-anywhere text-secondary">
                {children}
                {error && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {error}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t(onSubmit ? "common.cancel" : "close")}
              disabled={busy}
              onClick={onClose}
            />
            {actions}
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}

type PickProps = { label: string; disabled: boolean; exclude: Person[]; choose: (person: Person) => void };

export function PickPerson({ label, disabled, exclude, choose }: PickProps) {
  const { t } = useTranslation();
  const found = useRef(new Map<string, Person>());
  const find = async ({ search = "" }: { search?: string }) => {
    const { results } = await calendarService.people(search.trim());
    for (const person of results) found.current.set(person.id, person);
    return { results: results.filter((p) => !exclude.some((other) => other.id === p.id)) };
  };
  return (
    <Select<Person>
      infinite
      value={null}
      getValues={find}
      getOptionLabel={(p) => p.name}
      getOptionValue={(p) => p.id}
      onChange={(id) => {
        const person = id && found.current.get(id);
        if (person) choose(person);
      }}
      placeholder={label}
      disabled={disabled}
      emptyMessage={t("pz-calendar:no_people")}
      errorMessage={t("pz-calendar:people_error")}
    >
      <Select.Trigger variant="select-lg" className="w-full min-w-0">
        <Select.Value placeholder={label} />
      </Select.Trigger>
    </Select>
  );
}
