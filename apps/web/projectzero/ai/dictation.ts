// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

type TSpeechResult = { isFinal: boolean; 0?: { transcript: string } };

export type TRecognition = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onresult: ((event: { results: ArrayLike<TSpeechResult> }) => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};

type TSpeechBrowser = { SpeechRecognition?: new () => TRecognition; webkitSpeechRecognition?: new () => TRecognition };

export type TFailure = "permission" | "microphone" | "language" | "failed" | "empty";
export type TDictation =
  | { state: "starting" | "listening" | "finishing" | "cancelled" | TFailure }
  /** `refused` comes with the reason in the reader's language. */
  | { state: "added" | "refused"; text: string };

export function recognitionOf(browser: object) {
  const { SpeechRecognition, webkitSpeechRecognition } = browser as TSpeechBrowser;
  return SpeechRecognition ?? webkitSpeechRecognition;
}

export function appendDictation(draft: string, transcript: string, limit = Infinity) {
  const space = draft && !/\s$/.test(draft) ? " " : "";
  const remaining = limit - draft.length - space.length;
  if (remaining < 1) return draft;
  const added = transcript
    .trim()
    .slice(0, remaining)
    .replace(/[\uD800-\uDBFF]$/, "");
  return added ? draft + space + added : draft;
}

function failureOf(error: string): TFailure {
  if (error === "not-allowed" || error === "service-not-allowed") return "permission";
  if (error === "audio-capture") return "microphone";
  if (error === "language-not-supported") return "language";
  return error === "no-speech" ? "empty" : "failed";
}

export function createDictation(
  Recognition: NonNullable<ReturnType<typeof recognitionOf>>,
  locale: "ar-SA" | "en-US",
  publish: (event: TDictation) => void
) {
  let speech: TRecognition | undefined;
  let closed = false;
  let stopping = false;
  let transcript = "";

  // Invalidate callbacks before aborting. Engines can still deliver events that were already queued.
  const close = () => {
    closed = true;
    if (speech) {
      speech.onresult = null;
      // oxlint-disable-next-line unicorn/prefer-add-event-listener -- keep the native speech callbacks in one lifecycle.
      speech.onerror = null;
      speech.onstart = null;
      speech.onend = null;
    }
  };

  const cancel = () => {
    if (closed) return;
    close();
    try {
      speech?.abort();
    } catch {
      // The recognizer may already have stopped.
    }
  };

  const fail = (state: TFailure) => {
    if (closed) return;
    cancel();
    publish({ state });
  };

  return {
    cancel,
    start: () => {
      if (closed || speech) return;
      try {
        speech = new Recognition();
        speech.lang = locale;
        speech.continuous = true;
        speech.interimResults = false;
        speech.onstart = () => {
          if (!closed && !stopping) publish({ state: "listening" });
        };
        speech.onresult = ({ results }) => {
          if (closed) return;
          // The full list includes final phrases received before the latest result event.
          transcript = Array.from(results, (result) => (result.isFinal ? result[0]?.transcript.trim() : ""))
            .filter(Boolean)
            .join(" ");
        };
        // oxlint-disable-next-line unicorn/prefer-add-event-listener -- released alongside the other speech callbacks.
        speech.onerror = ({ error }) => fail(failureOf(error));
        speech.onend = () => {
          if (closed) return;
          close();
          publish(transcript ? { state: "added", text: transcript } : { state: "empty" });
        };
        publish({ state: "starting" });
        speech.start();
      } catch {
        fail("failed");
      }
    },
    stop: () => {
      if (closed || stopping) return;
      stopping = true;
      publish({ state: "finishing" });
      try {
        speech?.stop();
      } catch {
        fail("failed");
      }
    },
  };
}
