/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Node } from "@tiptap/core";
import type { Editor } from "@tiptap/core";
import { menuPosition, split } from "./tokens";

export const tokenName = "templateVariable";
const attr = "data-pz-variable";

/** Only text nodes can contain references. Never substitute inside a link destination or another attribute. */
export function descriptionChips(html: string, names: Map<string, string>) {
  const root = document.createElement("template");
  root.innerHTML = html;
  const walker = document.createTreeWalker(root.content, NodeFilter.SHOW_TEXT);
  const nodes: Text[] = [];
  while (walker.nextNode()) nodes.push(walker.currentNode as Text);
  for (const text of nodes) {
    if (!text.data.includes("{{") || text.parentElement?.closest("code,pre")) continue;
    text.replaceWith(
      ...split(text.data).map((token) => {
        if ("text" in token) return token.text;
        if (!token.key || !names.has(token.key)) return token.expr;
        const span = document.createElement("span");
        span.setAttribute(attr, token.key);
        span.textContent = token.expr;
        return span;
      })
    );
  }
  return root.innerHTML;
}

export function descriptionValue(html: string) {
  if (!html.includes(attr)) return html;
  const root = document.createElement("template");
  root.innerHTML = html;
  for (const span of root.content.querySelectorAll("span[" + attr + "]")) span.replaceWith(span.textContent ?? "");
  return root.innerHTML;
}

type Settings = {
  label: (key: string) => string;
  ready: (editor: Editor) => void;
  open: (rect: DOMRect, length: number) => void;
  multiline: boolean;
  classes: string;
};

export function variableNode({ label, ready, open, multiline, classes }: Settings) {
  return Node.create({
    name: tokenName,
    group: "inline",
    inline: true,
    atom: true,
    selectable: false,
    addAttributes: () => ({ key: { default: "" }, expr: { default: "" } }),
    parseHTML: () => [
      {
        tag: "span[" + attr + "]",
        getAttrs(element) {
          const key = element.getAttribute(attr);
          const expr = element.textContent ?? "";
          return key && /^\{\{\s*[a-z][a-z0-9_]{0,29}\s*\}\}$/.test(expr) && expr.slice(2, -2).trim() === key
            ? { key, expr }
            : false;
        },
      },
    ],
    renderHTML: ({ node }) => ["span", { [attr]: node.attrs.key }, String(node.attrs.expr)],
    renderText: ({ node }) => String(node.attrs.expr),
    addNodeView() {
      return ({ node }) => {
        const dom = document.createElement("span");
        dom.className = classes;
        dom.dir = "auto";
        dom.contentEditable = "false";
        dom.textContent = "⦃ " + label(String(node.attrs.key)) + " ⦄";
        dom.title = String(node.attrs.expr);
        return { dom };
      };
    },
    onCreate({ editor }) {
      ready(editor);
    },
    onUpdate({ editor, transaction }) {
      if (!transaction.docChanged || !editor.isFocused || editor.view.composing) return;
      const { empty, from, $from } = editor.state.selection;
      if (!empty) return;
      const prefix = $from.parent.textBetween(Math.max(0, $from.parentOffset - 3), $from.parentOffset, "", " ");
      const length = menuPosition(prefix, prefix.length, multiline);
      if (length) {
        const { left, top, bottom } = editor.view.coordsAtPos(from);
        open(new DOMRect(left, top, 1, bottom - top), length);
      }
    },
  });
}

export function titleContent(text: string, names: Map<string, string>) {
  return {
    type: "doc",
    content: split(text).map((token) => {
      if ("text" in token) return { type: "text", text: token.text };
      if (token.key && names.has(token.key)) return { type: tokenName, attrs: { key: token.key, expr: token.expr } };
      return { type: "text", text: token.expr };
    }),
  };
}

export const titleNodes = [
  Node.create({ name: "doc", topNode: true, content: "inline*" }),
  Node.create({ name: "text", group: "inline" }),
];
