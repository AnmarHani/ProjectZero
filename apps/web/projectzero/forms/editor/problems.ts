// SPDX-License-Identifier: AGPL-3.0-only

import type { TDefinition, TProblem } from "../types";

/** What the server said when it was asked to publish, and about which draft. */
export type TRefused = { problems: TProblem[]; draft: TDefinition };
export type TShownProblems = { form: Record<string, string>; items: Record<string, string[]>; ids: Set<string> };

/** Shown until that part is written on, because then it may be in order. */
export function shownProblems(
  refused: TRefused | null,
  draft: TDefinition,
  say: (code: string) => string
): TShownProblems {
  const shown: TShownProblems = { form: {}, items: {}, ids: new Set() };
  if (!refused) return shown;
  const before = refused.draft;
  const isSame: Record<string, boolean> = {
    no_title: draft.title === before.title,
    no_questions: draft.items === before.items,
    end_url: draft.end === before.end,
  };
  for (const { item: id, code } of refused.problems) {
    if (!id) {
      if (isSame[code]) shown.form[code] = say(code);
      continue;
    }
    const now = draft.items.find((item) => item.id === id);
    if (!now || now !== before.items.find((item) => item.id === id)) continue;
    (shown.items[id] ??= []).push(say(code));
    shown.ids.add(id);
  }
  return shown;
}
