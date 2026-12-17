// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { requestTypeService } from "@/orgdesk/services/request-type.service";
import type { TRequestTypeChange } from "@/orgdesk/services/request-type.service";
import type { TRequestType } from "../types";
import { withIds } from "./form-edit";

const PAUSE = 800;

/** The parts of a type that are saved while the person works. */
export type TTypeChange = Pick<TRequestTypeChange, "name" | "icon" | "draft" | "admins_can_read">;

/** Null until something is changed. A change counts as being saved from the moment it is made. */
export type TSaveState = "saving" | "saved" | "failed" | null;

/** What the server answered, with everything on it that was changed on the page meanwhile. */
const merge = (saved: TRequestType, mine: TRequestType | undefined, waiting: TTypeChange): TRequestType => ({
  ...saved,
  ...waiting,
  name: waiting.name ? { ...saved.name, ...waiting.name } : saved.name,
  draft: waiting.draft && mine ? { ...mine.draft, form: withIds(mine.draft.form, saved.draft.form) } : saved.draft,
});

/**
 * One request type on the page. Changes show at once and are saved after a short pause, one save at a time. If a
 * save fails, the changes stay on the page until the next one succeeds.
 */
export const useTypeDraft = (typeId: string) => {
  const { data: currentUser } = useUser();
  const [type, setType] = useState<TRequestType>();
  const [saveState, setSaveState] = useState<TSaveState>(null);
  const [error, setError] = useState<TOdError | null>(null);
  const waiting = useRef<TTypeChange>({});
  const sending = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const queue = useRef(Promise.resolve(true));
  const latest = useRef<TRequestType>(undefined);

  const show = useCallback((next: TRequestType) => {
    latest.current = next;
    setType(next);
  }, []);

  const { error: loadError, mutate: reload } = useSWR<TRequestType, TOdError>(
    ["od-request-type", currentUser?.id, typeId],
    () => requestTypeService.load(typeId),
    // The page holds changes of its own, so nothing is loaded over them.
    { revalidateOnFocus: false, revalidateOnReconnect: false, onSuccess: (loaded) => !latest.current && show(loaded) }
  );

  /** Saves what is waiting, after any save that still runs. Says whether everything is saved now. */
  const saveNow = useCallback((): Promise<boolean> => {
    clearTimeout(timer.current);
    queue.current = queue.current.then(async () => {
      const send = waiting.current;
      if (Object.keys(send).length === 0) return true;
      waiting.current = {};
      sending.current = true;
      setSaveState("saving");
      try {
        const saved = await requestTypeService.update(typeId, send);
        const merged = merge(saved, latest.current, waiting.current);
        // Without its new IDs, the next save would make every question a second time.
        if (waiting.current.draft) waiting.current.draft = merged.draft;
        show(merged);
        setError(null);
        setSaveState(Object.keys(waiting.current).length > 0 ? "saving" : "saved");
        return true;
      } catch (refusal) {
        waiting.current = { ...send, ...waiting.current };
        setError(refusal as TOdError);
        setSaveState("failed");
        return false;
      } finally {
        sending.current = false;
      }
    });
    return queue.current;
  }, [typeId, show]);

  const change = useCallback(
    (values: TTypeChange) => {
      if (!latest.current) return;
      waiting.current = { ...waiting.current, ...values };
      show({ ...latest.current, ...values, name: { ...latest.current.name, ...values.name } });
      setSaveState("saving");
      clearTimeout(timer.current);
      timer.current = setTimeout(() => void saveNow(), PAUSE);
    },
    [saveNow, show]
  );

  useEffect(() => {
    const saveWhenHidden = () => document.hidden && void saveNow();
    const warn = (event: BeforeUnloadEvent) => {
      if (sending.current || Object.keys(waiting.current).length > 0) event.preventDefault();
    };
    const saveAgain = () => void saveNow();
    document.addEventListener("visibilitychange", saveWhenHidden);
    window.addEventListener("online", saveAgain);
    window.addEventListener("beforeunload", warn);
    return () => {
      document.removeEventListener("visibilitychange", saveWhenHidden);
      window.removeEventListener("online", saveAgain);
      window.removeEventListener("beforeunload", warn);
      void saveNow();
    };
  }, [saveNow]);

  return { type, loadError, reload, change, saveNow, saveState, error };
};
