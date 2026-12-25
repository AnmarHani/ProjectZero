// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { askFill, linesOf, markOf, splitLines, stillProposed, targetOf } from "./fill";
import type { TFillPair, TSide } from "./fill";

export type TFillMoment = "before" | "waiting" | "filling" | "done" | "stopped" | "failed";

type TFillState = {
  moment: TFillMoment;
  /** Lines sent, lines filled in, lines that could not be translated. */
  total: number;
  filled: number;
  failed: number;
  /** The place in line, while others are served first. */
  position: number;
  /** In the reader's language. Empty when the server could not be reached. */
  error: string;
};

const BEFORE: TFillState = { moment: "before", total: 0, filled: 0, failed: 0, position: 0, error: "" };

/**
 * The Translate button of one form. `pairs` are the form's texts as they are now; `put` writes one text into
 * the form. A press fills in every empty side, never one that has text, and nothing is saved before the form's Save.
 */
export function useFill(pairs: TFillPair[], put: (key: string, side: TSide, text: string) => void) {
  const [state, setState] = useState(BEFORE);
  const [proposed, setProposed] = useState<Record<string, string>>({});
  const latest = useRef(pairs);
  latest.current = pairs;
  const write = useRef(put);
  write.current = put;
  const connection = useRef<AbortController>(undefined);

  useEffect(() => () => connection.current?.abort(), []);

  const isBusy = state.moment === "waiting" || state.moment === "filling";
  const kept = stillProposed(pairs, proposed);

  const start = async () => {
    const [lines, cannot] = splitLines(linesOf(latest.current));
    if (!lines.length && !cannot.length) return;
    connection.current?.abort();
    const { signal } = (connection.current = new AbortController());
    const change = (values: Partial<TFillState>) => !signal.aborted && setState((now) => ({ ...now, ...values }));
    const byNumber = new Map(lines.map((line) => [line.n, line]));
    const keyOf = new Map(lines.map((line) => [line.n, latest.current[line.n - 1].key]));
    let filled = 0;

    setProposed({});
    setState({ ...BEFORE, moment: lines.length ? "waiting" : "done", total: lines.length, failed: cannot.length });
    if (!lines.length) return;
    try {
      for await (const { name, data } of askFill(lines, signal)) {
        if (signal.aborted) return;
        if (name === "waiting") change({ position: data.position });
        else if (name === "line") {
          const asked = byNumber.get(data.n);
          const pair = asked && targetOf(latest.current, keyOf.get(asked.n)!, asked);
          // A field that the person typed in meanwhile keeps what they typed, and a removed row gets nothing.
          if (!asked || !pair) continue;
          byNumber.delete(data.n);
          write.current(pair.key, asked.to, data.text);
          setProposed((now) => ({ ...now, [markOf(pair.key, asked.to)]: data.text }));
          change({ moment: "filling", filled: (filled += 1) });
        } else {
          const error = name === "error" ? data.message : "";
          change({ moment: error ? "failed" : "done", failed: cannot.length + data.failed.length, error });
          return;
        }
      }
      change({ moment: "failed", failed: lines.length - filled + cannot.length });
    } catch (refusal) {
      if (signal.aborted) return;
      const { message, code } = refusal as { message?: string; code?: string };
      change({ moment: "failed", failed: lines.length - filled + cannot.length, error: (code && message) || "" });
    }
  };

  const stop = () => {
    connection.current?.abort();
    setState((now) => ({ ...now, moment: "stopped" }));
  };

  /** One Undo takes the whole press back. A text that the person changed since stays. */
  const undo = () => {
    stop();
    for (const pair of latest.current) {
      for (const side of ["en", "ar"] as const) {
        if (kept[markOf(pair.key, side)] !== undefined) write.current(pair.key, side, "");
      }
    }
    setProposed({});
    setState(BEFORE);
  };

  return {
    ...state,
    isBusy,
    /** How many texts a press would fill in now. */
    count: linesOf(pairs).length,
    canUndo: Object.keys(kept).length > 0,
    isProposed: (key: string, side: TSide) => kept[markOf(key, side)] !== undefined,
    /** Both sides of one pair, for `NameFields`' `proposed`. */
    proposedOf: (key: string) => ({
      en: kept[markOf(key, "en")] !== undefined,
      ar: kept[markOf(key, "ar")] !== undefined,
    }),
    start,
    stop,
    undo,
    /** After Save, nothing is proposed any more. */
    forget: () => {
      connection.current?.abort();
      setProposed({});
      setState(BEFORE);
    },
  };
}

export type TFill = ReturnType<typeof useFill>;
