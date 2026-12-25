// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { cn } from "@plane/utils";
import { piecesOf } from "./color";
import type { TColor, TColored } from "./color";

const COLORS: Record<TColor, string> = {
  text: "",
  string: "text-success-primary",
  value: "text-info-primary",
  word: "text-accent-primary",
  note: "text-tertiary",
};
/** Longer texts are not colored, because every piece costs the browser something. */
const LONGEST = 40_000;

type Props = {
  text: string;
  language?: TColored;
  /** What it is, for screen readers. */
  label: string;
  className?: string;
};

/** Code as it is, from left to right in every language. Whoever moves by keyboard can scroll it. */
export function CodeBlock({ text, language, label, className }: Props) {
  const pieces = useMemo(
    () => (language && text.length <= LONGEST ? piecesOf(text, language) : [{ text, color: "text" as const }]),
    [text, language]
  );
  return (
    <pre
      dir="ltr"
      role="group"
      aria-label={label}
      // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex
      tabIndex={0}
      className={cn(
        "vertical-scrollbar scrollbar-sm overflow-y-auto rounded-md bg-layer-1 px-3.5 py-3 text-start font-code text-caption-md-regular leading-5 break-all whitespace-pre-wrap text-primary",
        className
      )}
    >
      <code className="font-code">
        {pieces.map((piece, at) =>
          piece.color === "text" ? (
            piece.text
          ) : (
            // oxlint-disable-next-line react/no-array-index-key
            <span key={at} className={COLORS[piece.color]}>
              {piece.text}
            </span>
          )
        )}
      </code>
    </pre>
  );
}
