// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { useReloadTree } from "@/orgdesk/places/use-tree";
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
  const reloadTree = useReloadTree();
  const [type, setType] = useState<TRequestType>();
  const [saveState, setSaveState] = useState<TSaveState>(null);
  const [error, setError] = useState<TOdError | null>(null);
  const waiting = useRef<TTypeChange>({});
  const sending = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const queue = useRef<Promise<unknown>>(Promise.resolve());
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

  /** One call at a time, in the order in which they were asked for. */
  const inTurn = useCallback(<T>(call: () => Promise<T>): Promise<T> => {
    const done = queue.current.then(call);
    queue.current = done.catch(() => undefined);
    return done;
  }, []);

  const showSaved = useCallback(
    (saved: TRequestType) => {
      const merged = merge(saved, latest.current, waiting.current);
      // Without its new IDs, the next save would make every question a second time.
      if (waiting.current.draft) waiting.current.draft = merged.draft;
      show(merged);
    },
    [show]
  );

  /** Saves what is waiting. Answers why it could not, or null when everything is saved. */
  const saveNow = useCallback((): Promise<TOdError | null> => {
    clearTimeout(timer.current);
    return inTurn(async () => {
      const send = waiting.current;
      if (Object.keys(send).length === 0) return null;
      waiting.current = {};
      sending.current = true;
      setSaveState("saving");
      try {
        showSaved(await requestTypeService.update(typeId, send));
        if (send.name || send.icon) void reloadTree();
        setError(null);
        setSaveState(Object.keys(waiting.current).length > 0 ? "saving" : "saved");
        return null;
      } catch (refusal) {
        waiting.current = { ...send, ...waiting.current };
        setError(refusal as TOdError);
        setSaveState("failed");
        return refusal as TOdError;
      } finally {
        sending.current = false;
      }
    });
  }, [typeId, inTurn, showSaved, reloadTree]);

  /** Another call that answers the type, such as publishing. It waits until everything before it is saved. */
  const run = useCallback(
    async (call: () => Promise<TRequestType>) => {
      const refusal = await saveNow();
      if (refusal) throw refusal;
      showSaved(await inTurn(call));
    },
    [saveNow, inTurn, showSaved]
  );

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

  /** A change made from the type as it is at this moment, for changes that come faster than the page draws. */
  const changeFrom = useCallback(
    (make: (now: TRequestType) => TTypeChange) => latest.current && change(make(latest.current)),
    [change]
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

  return { type, loadError, reload, change, changeFrom, saveNow, run, saveState, error };
};
