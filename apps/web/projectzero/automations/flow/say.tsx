// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { createContext, Fragment, useContext, useMemo } from "react";
import { cn } from "@plane/utils";
import type { Kind, Step } from "../model";
import { useWords } from "../use-words";
import { NO_NAMES } from "./choices";
import { isShown, valueOf } from "./graph";
import { aboutOther, plain, said, sentence, stepName, type Names, type Piece, type Speaker } from "./sentence";
import { useFlowStore } from "./store";

export const NamesContext = createContext<Names>(NO_NAMES);

/** What turns the steps of the shown graph into sentences. */
export function useSpeaker(): Speaker {
  const { shown: graph, kinds } = useFlowStore();
  const names = useContext(NamesContext);
  const { t, currentLocale: locale } = useWords();
  return useMemo(() => ({ graph, kinds, names, t, locale }), [graph, kinds, names, t, locale]);
}

/** A sentence with its settings standing out, and what is missing as a dotted gap. */
export function Say({ pieces, className }: { pieces: Piece[]; className?: string }) {
  let at = 0;
  return (
    // Runs in the direction of the page, whatever language its settings are in.
    <span className={cn("text-secondary [unicode-bidi:isolate]", className)}>
      {pieces.map(({ type, text }) => {
        const key = `${type}${(at += text.length + 1)}`;
        if (type === "word") return <Fragment key={key}>{text}</Fragment>;
        return (
          <bdi
            key={key}
            className={
              type === "gap"
                ? "border-b border-dashed border-warning-strong text-warning-primary"
                : "[font-weight:500] text-primary"
            }
          >
            {text}
          </bdi>
        );
      })}
    </span>
  );
}

/** The quiet line below a sentence: where it counts, or which other task it is about. */
export function detailOf(step: Step, kind: Kind | undefined, speaker: Speaker) {
  const where = kind?.fields.find(({ type }) => type === "where");
  const place =
    where && isShown(where, step.params, kind!.fields) ? said(valueOf(step, where), where, step, speaker) : "";
  return place ? speaker.t("pz-flow:about_where", { where: place }) : aboutOther(step, kind, speaker);
}

/** All that a card shows, in words, for screen readers and for the list. */
export function useStepText(step: Step) {
  const speaker = useSpeaker();
  const kind = speaker.kinds.get(step.kind);
  const pieces = sentence(step, kind, speaker);
  return {
    kind,
    pieces,
    detail: detailOf(step, kind, speaker),
    text: plain(pieces),
    name: stepName(step, speaker.kinds),
  };
}
