// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { useReloadTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestTypeService } from "@/projectzero/services/request-type.service";
import { DraftChanges } from "./draft-changes";
import type { TTypeChange } from "./draft-changes";
import type { TRequestType } from "../types";
import { withIds } from "./form-edit";

const PAUSE = 800;

export type { TTypeChange } from "./draft-changes";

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
  const [error, setError] = useState<TPzError | null>(null);
  const waiting = useRef(new DraftChanges());
  const [reviewing, setReviewing] = useState(false);
  const sending = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const queue = useRef<Promise<unknown>>(Promise.resolve());
  const latest = useRef<TRequestType>(undefined);

  const show = useCallback((next: TRequestType) => {
    latest.current = next;
    setType(next);
  }, []);

  const { error: loadError, mutate: reload } = useSWR<TRequestType, TPzError>(
    ["pz-request-type", currentUser?.id, typeId],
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
      const merged = merge(saved, latest.current, waiting.current.fields);
      // Without its new IDs, the next save would make every question a second time.
      if (waiting.current.fields.draft) waiting.current.fields.draft = merged.draft;
      show(merged);
    },
    [show]
  );

  /** Saves what is waiting. Answers why it could not, or null when everything is saved. */
  const saveNow = useCallback((): Promise<TPzError | null> => {
    clearTimeout(timer.current);
    return inTurn(async () => {
      const send = waiting.current.take();
      if (!send) return null;
      sending.current = true;
      setSaveState("saving");
      try {
        showSaved(await requestTypeService.update(typeId, send));
        if (send.name || send.icon) void reloadTree();
        setError(null);
        setSaveState(waiting.current.pending && !waiting.current.reviewing ? "saving" : "saved");
        return null;
      } catch (refusal) {
        waiting.current.retry(send);
        setError(refusal as TPzError);
        setSaveState("failed");
        return refusal as TPzError;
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
    (values: TTypeChange, proposal = false) => {
      if (!latest.current) return;
      waiting.current.add(values, proposal);
      show({ ...latest.current, ...values, name: { ...latest.current.name, ...values.name } });
      clearTimeout(timer.current);
      if (waiting.current.reviewing) {
        setReviewing(true);
        return;
      }
      setSaveState("saving");
      timer.current = setTimeout(() => void saveNow(), PAUSE);
    },
    [saveNow, show]
  );

  /** A change made from the type as it is at this moment, for changes that come faster than the page draws. */
  const propose = useCallback(
    (make: (now: TRequestType) => TTypeChange) => latest.current && change(make(latest.current), true),
    [change]
  );

  /** Undo writes back any untouched proposals synchronously before releasing the save. */
  const finishReview = (keep: boolean) => {
    waiting.current.finishReview(keep);
    setReviewing(false);
    void saveNow();
  };

  useEffect(() => {
    const saveWhenHidden = () => document.hidden && void saveNow();
    const warn = (event: BeforeUnloadEvent) => {
      if (sending.current || waiting.current.pending) event.preventDefault();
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

  return { type, loadError, reload, change, propose, reviewing, finishReview, saveNow, run, saveState, error };
};
