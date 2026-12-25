// SPDX-License-Identifier: AGPL-3.0-only

import { Extension } from "@tiptap/core";
import type { Node } from "@tiptap/pm/model";
import { Plugin, PluginKey } from "@tiptap/pm/state";
import { Decoration, DecorationSet } from "@tiptap/pm/view";

/** What has something beside its text: a bullet, a number, a box to tick or a line. */
const KINDS = new Set(["bulletList", "orderedList", "taskList", "blockquote"]);

const directions = (doc: Node): DecorationSet => {
  const found: Decoration[] = [];
  doc.descendants((node, at) => {
    if (KINDS.has(node.type.name)) found.push(Decoration.node(at, at + node.nodeSize, { dir: "auto" }));
    return !node.isTextblock;
  });
  return DecorationSet.create(doc, found);
};

/** An English list keeps its bullets at its text on an Arabic page, and the other way round. It only shows, so nothing
 * of it is saved. */
export const ListDirection = Extension.create({
  name: "listDirection",
  addProseMirrorPlugins: () => [
    new Plugin<DecorationSet>({
      key: new PluginKey("listDirection"),
      state: {
        init: (_, { doc }) => directions(doc),
        apply: (change, shown) => (change.docChanged ? directions(change.doc) : shown),
      },
      props: {
        decorations(state) {
          return this.getState(state);
        },
      },
    }),
  ],
});
