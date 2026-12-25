// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TDictation, TFailure } from "./dictation";

/** What speech servers expect: 16,000 samples a second. */
const RATE = 16_000;
export const LONGEST_SECONDS = 120;

export type TSound = {
  /** Stops recording and gives a WAV file. */
  finish: () => Promise<Blob>;
  close: () => void;
};

/** A WAV file with one channel, which every speech server reads without further tools. */
export function wavOf(samples: Float32Array, rate = RATE) {
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const text = (at: number, word: string) => {
    for (let index = 0; index < word.length; index++) view.setUint8(at + index, word.charCodeAt(index));
  };
  text(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  text(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, "data");
  view.setUint32(40, samples.length * 2, true);
  for (const [index, sample] of samples.entries())
    view.setInt16(44 + index * 2, Math.max(-1, Math.min(1, sample)) * 0x7fff, true);
  return new Blob([view.buffer], { type: "audio/wav" });
}

export const canRecord = () => !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined";

export async function openMicrophone(): Promise<TSound> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const recorder = new MediaRecorder(stream);
  const pieces: Blob[] = [];
  recorder.addEventListener("dataavailable", ({ data }) => pieces.push(data));
  const close = () => {
    if (recorder.state !== "inactive") recorder.stop();
    for (const track of stream.getTracks()) track.stop();
  };
  recorder.start();
  return {
    close,
    finish: async () => {
      const stopped = new Promise((resolve) => {
        recorder.addEventListener("stop", resolve, { once: true });
      });
      close();
      await stopped;
      // Decoding also brings the recording to the rate of this context.
      const recorded = await new Blob(pieces).arrayBuffer();
      const sound = await new OfflineAudioContext(1, 1, RATE).decodeAudioData(recorded);
      return wavOf(sound.getChannelData(0).slice(0, LONGEST_SECONDS * RATE));
    },
  };
}

function failureOf(problem: unknown): TFailure {
  const name = problem instanceof Error ? problem.name : "";
  if (name === "NotAllowedError" || name === "SecurityError") return "permission";
  return name === "NotFoundError" || name === "NotReadableError" ? "microphone" : "failed";
}

/** Dictation through the speech server of the organization. It behaves like the one of the browser. */
export function createRecording(
  open: () => Promise<TSound>,
  textOf: (recording: Blob, signal: AbortSignal) => Promise<string>,
  publish: (event: TDictation) => void
) {
  const leaving = new AbortController();
  let sound: TSound | undefined;
  let longest: ReturnType<typeof setTimeout> | undefined;
  let closed = false;
  let stopping = false;

  const cancel = () => {
    if (closed) return;
    closed = true;
    clearTimeout(longest);
    leaving.abort();
    sound?.close();
  };
  const end = (event: TDictation) => {
    if (closed) return;
    cancel();
    publish(event);
  };
  const stop = async () => {
    if (closed || stopping) return;
    if (!sound) return end({ state: "cancelled" });
    stopping = true;
    clearTimeout(longest);
    publish({ state: "finishing" });
    try {
      const text = await textOf(await sound.finish(), leaving.signal);
      end(text ? { state: "added", text } : { state: "empty" });
    } catch (problem) {
      const { message } = problem as { message?: string };
      // Our server says why in the reader's language. What a browser says is not for readers.
      end(message && !(problem instanceof Error) ? { state: "refused", text: message } : { state: "failed" });
    }
    return undefined;
  };
  return {
    cancel,
    stop: () => void stop(),
    start: async () => {
      publish({ state: "starting" });
      try {
        const opened = await open();
        if (closed) return opened.close();
        sound = opened;
        publish({ state: "listening" });
        longest = setTimeout(() => void stop(), LONGEST_SECONDS * 1000);
      } catch (problem) {
        end({ state: failureOf(problem) });
      }
      return undefined;
    },
  };
}
