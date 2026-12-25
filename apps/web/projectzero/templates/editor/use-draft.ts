// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useRef, useState } from "react";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { templateService } from "@/projectzero/services/template.service";
import type { TPayload, TTemplateDetail } from "@/projectzero/services/template.service";
import { emptyDraft, withCycleRow } from "../draft";

/** `changed` waits to be saved; `stale` means somebody else saved a draft since this page read it. */
export type TSaveState = "saved" | "changed" | "saving" | "failed" | "stale";

const docOf = (template: TTemplateDetail): TPayload =>
  withCycleRow(template.draft ?? template.payload ?? emptyDraft(template.kind));

const WAIT = 1500;

/**
 * The template's draft as the page holds it, saved a moment after each change.
 * A draft is saved only over the revision it was read at, so that two people never overwrite each other unawares.
 */
export function useDraft(first: TTemplateDetail) {
  const [template, setTemplate] = useState(first);
  const [doc, setDoc] = useState(() => docOf(first));
  const [state, setState] = useState<TSaveState>("saved");
  const latest = useRef(doc);
  const saved = useRef(JSON.stringify(doc));
  const rev = useRef(first.draft_rev ?? 0);
  // The revision the server has, once it refused ours.
  const theirs = useRef<number | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const saving = useRef<Promise<boolean> | null>(null);

  const read = useCallback((answer: TTemplateDetail) => {
    const next = docOf(answer);
    setTemplate(answer);
    setDoc(next);
    latest.current = next;
    saved.current = JSON.stringify(next);
    rev.current = answer.draft_rev ?? 0;
    theirs.current = null;
    setState("saved");
  }, []);

  const send = useCallback(() => {
    const step = async (): Promise<boolean> => {
      if (JSON.stringify(latest.current) === saved.current) {
        setState("saved");
        return true;
      }
      if (theirs.current !== null) return false;
      const sending = JSON.stringify(latest.current);
      setState("saving");
      try {
        const answer = await templateService.change(template.id, { draft: latest.current, draft_rev: rev.current });
        rev.current = answer.draft_rev ?? rev.current + 1;
        saved.current = sending;
        setTemplate(answer);
      } catch (refusal) {
        const { code, details } = refusal as TPzError;
        if (code === "stale_draft") {
          theirs.current = Number(details.draft_rev);
          setState("stale");
        } else setState("failed");
        return false;
      }
      // Changes made while one was being saved are saved right after it.
      return step();
    };
    return step();
  }, [template.id]);

  /** Saves what is waiting, and says whether everything on the page is saved. */
  const saveNow = useCallback((): Promise<boolean> => {
    clearTimeout(timer.current);
    saving.current ??= send().finally(() => {
      saving.current = null;
    });
    return saving.current;
  }, [send]);

  const change = useCallback(
    (edit: (now: TPayload) => TPayload) => {
      const next = edit(latest.current);
      if (next === latest.current) return;
      latest.current = next;
      setDoc(next);
      if (theirs.current !== null) return;
      setState("changed");
      clearTimeout(timer.current);
      timer.current = setTimeout(() => void saveNow(), WAIT);
    },
    [saveNow]
  );

  /** After somebody else saved: their draft replaces what is on the page. */
  const loadTheirs = useCallback(async () => read(await templateService.read(template.id)), [read, template.id]);

  /** After somebody else saved: what is on the page replaces their draft. */
  const keepMine = useCallback(() => {
    if (theirs.current === null) return;
    rev.current = theirs.current;
    theirs.current = null;
    void saveNow();
  }, [saveNow]);

  // What is not saved yet is not lost by leaving without a word.
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (JSON.stringify(latest.current) !== saved.current) event.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("beforeunload", warn);
      clearTimeout(timer.current);
    };
  }, []);

  return {
    template,
    setTemplate,
    doc,
    state,
    revision: () => rev.current,
    change,
    saveNow,
    read,
    loadTheirs,
    keepMine,
  };
}

export type TDraft = ReturnType<typeof useDraft>;
