// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { appendDictation, createDictation, recognitionOf } from "./dictation";
import type { TDictation, TRecognition } from "./dictation";

class Speech implements TRecognition {
  lang = "";
  continuous = false;
  interimResults = true;
  onend: TRecognition["onend"] = null;
  onstart: TRecognition["onstart"] = null;
  onresult: TRecognition["onresult"] = null;
  onerror: TRecognition["onerror"] = null;
  stops = 0;
  aborts = 0;
  static last: Speech;

  constructor() {
    Speech.last = this;
  }

  start() {
    this.onstart?.();
  }

  stop() {
    this.stops++;
  }

  abort() {
    this.aborts++;
  }
}

const phrases = {
  results: [
    { isFinal: true, 0: { transcript: "راجع الخطة" } },
    { isFinal: false, 0: { transcript: "partial" } },
    { isFinal: true, 0: { transcript: "غدًا" } },
  ],
};

test("recognition supports both browser names and permits a typing-only browser", () => {
  class WebKit extends Speech {}
  assert.equal(recognitionOf({}), undefined);
  assert.equal(recognitionOf({ webkitSpeechRecognition: WebKit }), WebKit);
  assert.equal(recognitionOf({ SpeechRecognition: Speech, webkitSpeechRecognition: WebKit }), Speech);
});

test("stop flushes complete phrases once in the selected language", () => {
  const events: TDictation[] = [];
  const session = createDictation(Speech, "ar-SA", (event) => events.push(event));
  assert.deepEqual(events, []);
  session.start();
  const speech = Speech.last;
  assert.equal(speech.lang, "ar-SA");
  assert.equal(speech.continuous, true);
  assert.equal(speech.interimResults, false);
  session.stop();
  session.stop();
  assert.equal(speech.stops, 1);
  speech.onresult?.(phrases);
  assert.deepEqual(events, [{ state: "starting" }, { state: "listening" }, { state: "finishing" }]);
  const end = speech.onend;
  end?.();
  end?.();
  assert.deepEqual(events.slice(3), [{ state: "added", text: "راجع الخطة غدًا" }]);
});

test("cancel rejects already queued events and an error suppresses pending text", () => {
  const events: TDictation[] = [];
  const session = createDictation(Speech, "en-US", (event) => events.push(event));
  session.start();
  const speech = Speech.last;
  const { onresult, onend, onerror } = speech;
  onresult?.(phrases);
  session.cancel();
  onresult?.(phrases);
  onend?.();
  onerror?.({ error: "aborted" });
  assert.equal(speech.aborts, 1);
  assert.deepEqual(events, [{ state: "starting" }, { state: "listening" }]);

  createDictation(Speech, "en-US", (event) => events.push(event)).start();
  Speech.last.onresult?.(phrases);
  const endAfterError = Speech.last.onend;
  Speech.last.onerror?.({ error: "not-allowed" });
  endAfterError?.();
  assert.deepEqual(events.slice(2), [{ state: "starting" }, { state: "listening" }, { state: "permission" }]);
});

test("empty speech and constructor failures report a recoverable status", () => {
  class BrokenSpeech extends Speech {
    constructor() {
      super();
      throw new Error("Unavailable");
    }
  }
  const events: TDictation[] = [];
  createDictation(Speech, "en-US", (event) => events.push(event)).start();
  Speech.last.onend?.();
  createDictation(BrokenSpeech, "en-US", (event) => events.push(event)).start();
  assert.deepEqual(events, [{ state: "starting" }, { state: "listening" }, { state: "empty" }, { state: "failed" }]);
});

test("transcripts append to the current text without losing existing space or splitting a character", () => {
  assert.equal(appendDictation("Typed", "it worked"), "Typed it worked");
  assert.equal(appendDictation("سطر أول\n", "سطر آخر"), "سطر أول\nسطر آخر");
  assert.equal(appendDictation("Typed", " "), "Typed");
  assert.equal(appendDictation("Typed", "😃 later", 7), "Typed");
  assert.equal(appendDictation("Typed", "another line", 10), "Typed anot");
});
