// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useRef, useState } from "react";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { formService } from "./form.service";
import type { TSaved } from "./form.service";
import type { TDefinition, TForm } from "./types";

const PAUSE = 700;
/** Changes to one text within this time are one step back. */
const ONE_STEP = 1500;
const MOST_STEPS = 100;

export type TSaveState = "saved" | "saving" | "failed" | "conflict";
export type TDraft = {
  value: TDefinition;
  /** `step` names the text that is being written, so that undo does not go letter by letter. */
  change: (next: (before: TDefinition) => TDefinition, step?: string) => void;
  undo?: () => void;
  redo?: () => void;
  state: TSaveState;
  /** Saves what is not saved yet. False when that did not work. */
  save: () => Promise<boolean>;
};

/** The draft of a form while it is changed: every step can be undone, and it saves itself. */
export function useDraft(form: TForm, onSaved: (saved: TSaved & { draft: TDefinition }) => void): TDraft {
  const [value, setValue] = useState(form.draft);
  const [state, setState] = useState<TSaveState>("saved");
  const [past, setPast] = useState<TDefinition[]>([]);
  const [future, setFuture] = useState<TDefinition[]>([]);
  const latest = useRef(value);
  const saved = useRef(value);
  const revision = useRef(form.revision);
  const step = useRef<{ name?: string; at: number }>({ at: 0 });
  const running = useRef<Promise<boolean>>(undefined);
  const timer = useRef<number>(undefined);
  const told = useRef(onSaved);
  told.current = onSaved;
  const { id } = form;

  const save = useCallback(() => {
    window.clearTimeout(timer.current);
    running.current ??= (async () => {
      try {
        // Written on while the last one was on its way.
        while (saved.current !== latest.current) {
          setState("saving");
          const draft = latest.current;
          // oxlint-disable-next-line no-await-in-loop -- one after the other, each with the revision of the last
          const answer = await formService.saveDraft(id, draft, revision.current);
          revision.current = answer.revision;
          saved.current = draft;
          told.current({ ...answer, draft });
        }
        setState("saved");
        return true;
      } catch (error) {
        setState((error as TPzError).code === "changed_elsewhere" ? "conflict" : "failed");
        return false;
      } finally {
        running.current = undefined;
      }
    })();
    return running.current;
  }, [id]);

  const put = useCallback(
    (next: TDefinition) => {
      latest.current = next;
      setValue(next);
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => void save(), PAUSE);
    },
    [save]
  );

  const change = useCallback(
    (make: (before: TDefinition) => TDefinition, name?: string) => {
      const before = latest.current;
      const next = make(before);
      if (next === before) return;
      const now = Date.now();
      const isSameStep = !!name && step.current.name === name && now - step.current.at < ONE_STEP;
      step.current = { name, at: now };
      if (!isSameStep) setPast((steps) => [...steps, before].slice(-MOST_STEPS));
      setFuture([]);
      put(next);
    },
    [put]
  );
  const go = (from: TDefinition[], setFrom: typeof setPast, setTo: typeof setPast) => () => {
    const to = from.at(-1);
    if (!to) return;
    // Read now: the list is written later, when this is no longer the latest.
    const now = latest.current;
    step.current = { at: 0 };
    setFrom(from.slice(0, -1));
    setTo((steps) => [...steps, now]);
    put(to);
  };

  useEffect(() => {
    const again = () => saved.current !== latest.current && void save();
    const warn = (event: BeforeUnloadEvent) => {
      if (saved.current === latest.current) return;
      again();
      event.preventDefault();
    };
    window.addEventListener("online", again);
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("online", again);
      window.removeEventListener("beforeunload", warn);
      again();
    };
  }, [save]);

  return {
    value,
    change,
    undo: past.length ? go(past, setPast, setFuture) : undefined,
    redo: future.length ? go(future, setFuture, setPast) : undefined,
    state,
    save,
  };
}
