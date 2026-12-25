// SPDX-License-Identifier: AGPL-3.0-only

import { getDirection } from "@plane/i18n";
import type { TLanguage } from "@plane/i18n";
import { cn, useBrand } from "@plane/utils";
import { DEFAULT_COLOUR, readableInk } from "@/projectzero/brand/ink";
import { Shape } from "./shapes";
import type { TDrawing } from "./types";

const FIELD = "block h-2.5 rounded-sm border border-subtle";

/** The place for an answer, as small as a card is. */
function Answer({ type, options }: TDrawing[number]) {
  if (type === "section") return null;
  if (type === "scale" || type === "stars" || type === "yes_no")
    return (
      <span className="flex gap-1">
        {Array.from({ length: type === "yes_no" ? 2 : Math.min(options || 5, 7) }, (_, at) => (
          <span key={at} className={cn(FIELD, "w-3", type === "yes_no" && "w-6")} />
        ))}
      </span>
    );
  if (type === "choice" || type === "choices" || type === "ranking")
    return (
      <span className="flex gap-1">
        {[0, 1].map((at) => (
          <span key={at} className={cn(FIELD, "flex-1")} />
        ))}
      </span>
    );
  return <span className={FIELD} />;
}

type Props = { drawing: TDrawing; color?: string | null; language?: TLanguage; className?: string };

/** The page of the form, drawn small: its band with the shapes of its questions, and the first of them beside it. */
export function FormDrawing({ drawing, color, language, className }: Props) {
  const brand = useBrand();
  const colour = color ?? brand.primary_color ?? DEFAULT_COLOUR;
  const questions = drawing.filter(({ type }) => type !== "section");
  return (
    <span
      aria-hidden
      dir={language && getDirection(language)}
      className={cn("flex aspect-[240/132] w-full overflow-hidden bg-surface-1", className)}
    >
      <span
        className="grid w-[34%] shrink-0 place-content-center gap-1.5"
        style={{
          backgroundColor: colour,
          color: readableInk(colour),
          gridTemplateColumns: questions.length > 1 ? "auto auto" : "auto",
        }}
      >
        {questions.map(({ type, title }, at) => (
          // oxlint-disable-next-line react/no-array-index-key -- a drawing, never put in another order
          <Shape key={`${title}${at}`} type={type} className={questions.length > 2 ? "size-5" : "size-7"} />
        ))}
      </span>
      <span className="flex min-w-0 flex-1 flex-col justify-center gap-2.5 px-3">
        {questions.length ? (
          questions.slice(0, 3).map((question, at) => (
            // oxlint-disable-next-line react/no-array-index-key -- as above
            <span key={`${question.title}${at}`} className="flex flex-col gap-1">
              <span className="truncate text-(length:--text-9) leading-tight font-medium text-secondary">
                {question.title || " "}
              </span>
              <Answer {...question} />
            </span>
          ))
        ) : (
          <>
            <span className="h-2 w-2/3 rounded-sm bg-layer-3" />
            <span className={FIELD} />
          </>
        )}
      </span>
    </span>
  );
}
