// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef } from "react";
import type { RefObject } from "react";
import { reaction } from "mobx";
import type { EditorRefApi } from "@plane/editor";
import { useSticky } from "@/hooks/use-stickies";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";

/** Shows in the editor what was written into the same sticky elsewhere: in another tab, on another computer, or in the
 * list while it floats. Returns the function that is told what is typed here. */
export const useStickyText = (editor: RefObject<EditorRefApi | null>, id: string | undefined) => {
  const { stickies: floating } = useOrgdesk();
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
