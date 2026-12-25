// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { EditorRefApi } from "@plane/editor";
import { AiPanel } from "./panel";
import { htmlOf, selectedText } from "./text";

type Props = { editorRef: EditorRefApi | null; isOpen: boolean; onClose: () => void };

/** What opens at the AI sign beside a block of a page. The block is selected then. */
export function PageAi({ editorRef, isOpen, onClose }: Props) {
  return isOpen ? <OpenPageAi editorRef={editorRef} onClose={onClose} /> : null;
}

function OpenPageAi({ editorRef, onClose }: Omit<Props, "isOpen">) {
  const [text] = useState(() => selectedText(editorRef));
  return (
    <div className="max-w-[calc(100vw-2rem)] rounded-lg border-[0.5px] border-strong bg-surface-1 p-3 shadow-raised-200">
      <AiPanel
        text={text}
        onInsert={(answer) => editorRef?.insertText(htmlOf(answer), true)}
        onReplace={(answer) => editorRef?.insertText(htmlOf(answer), false)}
        onClose={onClose}
      />
    </div>
  );
}
