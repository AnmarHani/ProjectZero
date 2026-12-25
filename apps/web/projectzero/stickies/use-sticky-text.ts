// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import { reaction } from "mobx";
import type { EditorRefApi } from "@plane/editor";
import { useSticky } from "@/hooks/use-stickies";
import { useProjectZero } from "@/projectzero/store/use-projectzero";

/** Shows in the editor what was written into the same sticky elsewhere: in another tab, on another computer, or in the
 * list while it floats. Returns the function that is told what is typed here. */
export const useStickyText = (editor: RefObject<EditorRefApi | null>, id: string | undefined) => {
  const { stickies: floating } = useProjectZero();
  const { stickies } = useSticky();
  const shown = useRef(id && stickies[id]?.description_html);

  useEffect(
    () =>
      reaction(
        () => (id ? stickies[id]?.description_html : undefined),
        (html) => {
          if (html === undefined || html === shown.current) return;
          shown.current = html;
          editor.current?.setEditorValue(html);
        }
      ),
    [editor, id, stickies]
  );

  return (html: string) => {
    shown.current = html;
    if (id) floating.keeper.type(id, html);
  };
};

/** Whoever adds a sticky wants to write in it. Returns whether a card that appears now begins with the cursor in it. */
export const useCursor = (editor: RefObject<EditorRefApi | null>, id: string | undefined) => {
  const { stickies: floating } = useProjectZero();
  const [isNew] = useState(() => !!id && floating.toWrite === id);

  useEffect(
    () =>
      reaction(
        () => !!id && floating.toWrite === id,
        (isWanted) => {
          if (!isWanted) return;
          floating.write(null);
          editor.current?.focus("end");
        },
        { fireImmediately: true }
      ),
    [editor, floating, id]
  );

  return isNew;
};
