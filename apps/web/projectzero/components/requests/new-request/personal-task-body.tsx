// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import { useParams, usePathname } from "next/navigation";
import { useFormContext } from "react-hook-form";
import { Button } from "@makeplane/propel/components/button";
import { DialogActions, DialogBody, DialogMain } from "@makeplane/propel/components/dialog";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { LockOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { useUser } from "@/hooks/store/user";
import { PersonalTaskPills } from "@/projectzero/components/personal-tasks/pills";
import { RepeatDetails, RepeatSelect } from "@/projectzero/components/personal-tasks/repeat";
import { usePersonalTasks } from "@/projectzero/components/personal-tasks/use-personal-tasks";
import type { TPersonalTask } from "@/projectzero/services/personal-task.service";
import { LeaveButton } from "./leave";
import { useNewWorkWindow } from "./use-new-work";

type TFields = Pick<TPersonalTask, "notes" | "due_on" | "priority" | "repeat">;

const EMPTY: TFields = { notes: "", due_on: null, priority: "none", repeat: null };

/** A task that only this person sees, with the few things one says while writing it down. */
export const PersonalTaskBody = observer(function PersonalTaskBody({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const pathname = usePathname();
  const { data: currentUser } = useUser();
  const { add } = usePersonalTasks();
  const { read, keep, submit, run, busy, setBusy, goToTitle } = useNewWorkWindow();
  const { watch, trigger, clearErrors } = useFormContext<TIssue>();
  const [fields, setFields] = useState<TFields>(() => ({ ...EMPTY, ...read<TFields>("personal") }));
  const change = (values: Partial<TFields>) => setFields((now) => ({ ...now, ...values }));
  const title = (watch("name") ?? "").trim();

  useEffect(() => keep("personal", fields), [fields, keep]);
  useEffect(() => {
    if (title) clearErrors("name");
  }, [title, clearErrors]);

  const save = () =>
    run(async () => {
      if (!(await trigger("name"))) return goToTitle();
      setBusy("add");
      if (!(await add({ title, ...fields }))) return;
      onDone();
      const tasks = `/${workspaceSlug?.toString()}/profile/${currentUser?.id}/personal-tasks/`;
      if (pathname.includes("/personal-tasks")) return;
      setToast({
        type: "success",
        title: t("pz-new-request:task.added"),
        actionItems: [{ label: t("pz-new-request:open"), href: tasks, primary: true }],
      });
    });

  useEffect(() => {
    submit.current = () => void save();
  });

  return (
    <>
      <DialogMain>
        <DialogBody render={<div className="vertical-scrollbar -me-1.5 scrollbar-sm" />}>
          <TextAreaField
            size="lg"
            rows={3}
            autoResize
            maxRows={12}
            label={t("pz-new-request:task.note")}
            maxLength={20_000}
            dir={fields.notes ? "auto" : undefined}
            value={fields.notes}
            onChange={(event) => change({ notes: event.target.value })}
          />
        </DialogBody>
        <div className="flex shrink-0 flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <PersonalTaskPills task={fields} onChange={change} />
            <RepeatSelect
              value={fields.repeat}
              onChange={(repeat) => change({ repeat })}
              disabled={!!busy}
              variant="pill-md"
            />
          </div>
          {fields.repeat && <RepeatDetails value={fields.repeat} onChange={(repeat) => change({ repeat })} />}
        </div>
        <p className="flex shrink-0 items-center gap-1.5 text-body-xs-regular text-tertiary">
          <LockOutline className="size-3.5 shrink-0" aria-hidden="true" />
          {t("pz-new-request:task.only_you")}
        </p>
      </DialogMain>
      <DialogActions>
        <LeaveButton isChanged={!!title || !!fields.notes.trim()} />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          type="submit"
          label={t(busy ? "pz-new-request:task.adding" : "pz-new-request:task.add")}
          loading={!!busy}
          disabled={!!busy}
        />
      </DialogActions>
    </>
  );
});
