// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { askAi } from "./write";
import type { TAiRequest } from "./write";

type TWriting = {
  moment: "before" | "waiting" | "writing" | "done" | "stopped" | "failed";
  answer: string;
  /** The place in line, while others are served first. */
  position: number;
  seconds: number;
  /** In the reader's language. Empty when the server could not be reached. */
  error: string;
};

const BEFORE: TWriting = { moment: "before", answer: "", position: 0, seconds: 0, error: "" };

/** One request to the AI server at a time. Closing what uses it stops the server. */
export function useAiWriting() {
  const [writing, setWriting] = useState(BEFORE);
  const asked = useRef<TAiRequest>(undefined);
  const connection = useRef<AbortController>(undefined);
  const isBusy = writing.moment === "waiting" || writing.moment === "writing";

  useEffect(() => () => connection.current?.abort(), []);

  useEffect(() => {
    if (!isBusy) return;
    const timer = setInterval(() => setWriting((now) => ({ ...now, seconds: now.seconds + 1 })), 1000);
    return () => clearInterval(timer);
  }, [isBusy]);

  const ask = async (request: TAiRequest) => {
    asked.current = request;
    connection.current?.abort();
    const { signal } = (connection.current = new AbortController());
    const change = (values: Partial<TWriting>) => !signal.aborted && setWriting((now) => ({ ...now, ...values }));

    setWriting({ ...BEFORE, moment: "waiting" });
    let answer = "";
    try {
      for await (const { name, data } of askAi(request, signal)) {
        if (name === "waiting") change({ position: data.position });
        else if (name === "delta") change({ moment: "writing", answer: (answer += data.text) });
        else if (name === "done") return change({ moment: "done" });
        else return change({ moment: "failed", error: data.message });
      }
      change({ moment: "failed" });
    } catch (refusal) {
      const { message, code } = refusal as { message?: string; code?: string };
      change({ moment: "failed", error: (typeof code === "string" && message) || "" });
    }
  };

  return {
    ...writing,
    isBusy,
    ask,
    askAgain: () => asked.current && void ask(asked.current),
    stop: () => {
      connection.current?.abort();
      setWriting((now) => ({ ...now, moment: now.answer ? "stopped" : "before" }));
    },
    discard: () => setWriting(BEFORE),
  };
}
