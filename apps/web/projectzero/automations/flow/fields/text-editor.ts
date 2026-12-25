// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Node } from "@tiptap/core";
import type { Editor } from "@tiptap/core";
import { partsOf } from "../values";
import { brokenClass, chipClass } from "./chip";

const VALUE = "flowValue";

type Settings = {
  /** The words of a chip, and whether it can be read. */
  look: (raw: string) => { text: string; isBroken: boolean };
  /** A click on a chip, with its place in the text. */
  open: (raw: string, at: number, chip: HTMLElement) => void;
};

/** A text of plain words and inserted values. A line break is a character like any other. */
export const textNodes = ({ look, open }: Settings) => [
  Node.create({ name: "doc", topNode: true, content: "inline*" }),
  Node.create({ name: "text", group: "inline" }),
  Node.create({
    name: VALUE,
    group: "inline",
    inline: true,
    atom: true,
    selectable: true,
    addAttributes: () => ({ raw: { default: "" } }),
    parseHTML: () => [],
    renderHTML: ({ node }) => ["span", {}, String(node.attrs.raw)],
    renderText: ({ node }) => String(node.attrs.raw),
    addNodeView() {
      return ({ node, getPos }) => {
        const raw = String(node.attrs.raw);
        const { text, isBroken } = look(raw);
        const dom = document.createElement("span");
        dom.className = isBroken ? brokenClass : chipClass;
        dom.dir = "auto";
        dom.contentEditable = "false";
        dom.dataset.value = raw;
        dom.textContent = text;
        dom.addEventListener("click", () => {
          const at = getPos();
          if (at !== undefined) open(raw, at, dom);
        });
        return { dom };
      };
    },
  }),
];

const nodeOf = (raw: string) => ({ type: VALUE, attrs: { raw } });
export const contentOf = (text: string) =>
  partsOf(text).map((part) => (part.type === "text" ? { type: "text", text: part.text } : nodeOf(part.raw)));
export const docOf = (text: string) => ({ type: "doc", content: contentOf(text) });

/** Puts a value in the place of the chosen words, with `before` characters in front of them. */
export function insertValue(editor: Editor, raw: string, before = 0) {
  const { from, to } = editor.state.selection;
  editor
    .chain()
    .focus()
    .insertContentAt({ from: Math.max(0, from - before), to }, nodeOf(raw))
    .run();
}
export function replaceValue(editor: Editor, at: number, raw: string | null) {
  const range = { from: at, to: at + 1 };
  if (raw === null) editor.chain().focus().deleteRange(range).run();
  else editor.chain().focus().insertContentAt(range, nodeOf(raw)).run();
}

/** Turns `{{ … }}` that somebody typed into a chip as soon as it is closed. */
export function closeTyped(editor: Editor) {
  editor.state.doc.descendants((node, at) => {
    if (!node.isText || !node.text?.includes("}}")) return true;
    let offset = at;
    for (const part of partsOf(node.text)) {
      const length = part.type === "text" ? part.text.length : part.raw.length;
      if (part.type === "value") {
        editor.commands.insertContentAt({ from: offset, to: offset + length }, nodeOf(part.raw));
        return false;
      }
      offset += length;
    }
    return true;
  });
}
