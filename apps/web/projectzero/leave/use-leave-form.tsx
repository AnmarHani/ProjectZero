// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedPayloadDate } from "@plane/utils";
import { DayField } from "@/projectzero/components/day-field";
import { useReason } from "@/projectzero/components/reason-dialog";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { ProjectZeroPersonPicker } from "@/projectzero/people/manager-select";
import { leaveService } from "./leave.service";
import type { TLeave } from "./leave.service";
import { useReloadLeave } from "./use-leave";

type TForm = {
  fields: ReactNode;
  /** It can ask for a reason, in a window of its own. */
  dialog: ReactNode;
  isBusy: boolean;
  isSame: boolean;
  /** Whether it was done. */
  save: () => Promise<boolean>;
  end: () => Promise<boolean>;
};

/** Two days and one person. `userId` is for whoever sets it for somebody else. */
export function useLeaveForm(leave: TLeave | null, userId?: string): TForm {
  const { t } = useTranslation();
  const reload = useReloadLeave();
  const { withReason, reasonDialog } = useReason();
  const today = renderFormattedPayloadDate(new Date()) ?? "";
  const [startsOn, setStartsOn] = useState(leave?.starts_on ?? "");
  const [endsOn, setEndsOn] = useState(leave?.ends_on ?? "");
  const [standIn, setStandIn] = useState(leave?.stand_in ?? null);
  const [error, setError] = useState<{ code: string; message: string } | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const change = <T,>(set: (value: T) => void) => {
    return (value: T) => {
      set(value);
      setError(null);
    };
  };

  const run = async (call: () => Promise<TLeave | null | undefined>, done: string) => {
    setIsBusy(true);
    setError(null);
    try {
      const answer = await call();
      if (answer === undefined) return false;
      await reload();
      setToast({ type: "success", title: t(done) });
      return true;
    } catch (refusal) {
      const { code, message } = refusal as TPzError;
      setError({ code, message: message || t("pz-common:try_again") });
      return false;
    } finally {
      setIsBusy(false);
    }
  };

  const save = async () => {
    if (!startsOn || !endsOn) {
      setError({ code: startsOn ? "no_end" : "no_start", message: t("pz-leave:day_missing") });
      return false;
    }
    const days = { starts_on: startsOn, ends_on: endsOn };
    return run(async () => {
      let isSaved = false;
      const saved = await withReason((reason) =>
        leaveService.save(userId, days, standIn?.id ?? null, reason).then((answer) => {
          isSaved = true;
          return answer;
        })
      );
      return isSaved ? saved : undefined;
    }, "pz-leave:saved");
  };

  const end = () => run(() => leaveService.end(userId), leave?.now ? "pz-leave:ended" : "pz-leave:removed");

  const ofDays = error?.code === "no_end" || error?.code === "ends_before_it_starts" || error?.code === "leave_is_over";
  const ofPerson = error?.code === "own_stand_in";
  const fields = (
    <div className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <DayField
          required
          label={t("pz-leave:starts_on")}
          value={startsOn}
          onChange={change(setStartsOn)}
          error={error?.code === "no_start" ? error.message : undefined}
          disabled={isBusy}
        />
        <DayField
          required
          label={t("pz-leave:ends_on")}
          value={endsOn}
          onChange={change(setEndsOn)}
          min={startsOn > today ? startsOn : today}
          error={ofDays ? error?.message : undefined}
          disabled={isBusy}
        />
      </div>
      <ProjectZeroPersonPicker
        label={t("pz-leave:stand_in")}
        value={standIn}
        onChange={change(setStandIn)}
        hint={t(userId ? "pz-leave:stand_in_about_them" : "pz-leave:stand_in_about")}
        error={ofPerson ? error?.message : undefined}
        disabled={isBusy}
      />
      {error && !ofDays && !ofPerson && error.code !== "no_start" && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {error.message}
        </p>
      )}
    </div>
  );

  const isSame =
    startsOn === (leave?.starts_on ?? "") &&
    endsOn === (leave?.ends_on ?? "") &&
    (standIn?.id ?? null) === (leave?.stand_in?.id ?? null);
  return { fields, dialog: reasonDialog, isBusy, isSame, save, end };
}
