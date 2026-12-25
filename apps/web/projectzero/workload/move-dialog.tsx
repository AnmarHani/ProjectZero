// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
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
import { useTranslation } from "@plane/i18n";
import { DayField } from "@/projectzero/components/day-field";
import { SearchSelect } from "@/projectzero/components/search-select";
import { handedOver } from "./plan";
import { useMove } from "./use-move";
import type { TPerson, TTask } from "./workload.service";

type Props = {
  task: TTask;
  /** Whose work it is moved from. Without one only the dates are asked for. */
  person?: string;
  people: TPerson["person"][];
  onClose: () => void;
};

/** What dragging does, for the keyboard, for a phone and for days that are not on the screen. */
export function MoveDialog({ task, person, people, onClose }: Props) {
  const { t } = useTranslation();
  const { busy, move } = useMove();
  const [who, setWho] = useState(person ?? "");
  const [start, setStart] = useState(task.start_date ?? "");
  const [due, setDue] = useState(task.target_date ?? "");

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const plan = {
      assignee_ids: person ? handedOver(task.assignees, person, who) : task.assignees,
      start_date: start || null,
      target_date: due || null,
    };
    if (await move(task, plan)) onClose();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="sm">
        <form noValidate className="contents" onSubmit={(event) => void submit(event)}>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t(person ? "pz-workload:move.title" : "pz-workload:move.dates")}</DialogTitle>
                <DialogDescription>
                  <bdi>{task.name}</bdi>
                </DialogDescription>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4 pb-2">
                {person && people.length > 1 && (
                  <SearchSelect
                    label={t("pz-workload:move.person")}
                    placeholder={t("pz-forms:choose")}
                    options={people.map(({ id, display_name }) => ({ value: id, label: display_name }))}
                    value={who}
                    onChange={setWho}
                    disabled={busy}
                  />
                )}
                <DayField
                  label={t("start_date")}
                  value={start}
                  onChange={setStart}
                  max={due || undefined}
                  disabled={busy}
                />
                <DayField
                  label={t("due_date")}
                  value={due}
                  onChange={setDue}
                  min={start || undefined}
                  disabled={busy}
                />
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              label={t("common.cancel")}
              size="md"
              variant="secondary"
              stretch="auto"
              disabled={busy}
              onClick={onClose}
            />
            <Button
              type="submit"
              label={t(person ? "pz-workload:move.open" : "common.save_changes")}
              size="md"
              variant="primary"
              stretch="auto"
              loading={busy}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
