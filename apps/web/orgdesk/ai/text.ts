// SPDX-License-Identifier: AGPL-3.0-only

import type { EditorRefApi } from "@plane/editor";

const LINE_END = /<br\s*\/?>|<\/(?:li|tr)>/gi;
const PARAGRAPH_END = /<\/(?:p|h[1-6]|ul|ol|pre|table)>/gi;
const ENTITIES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;" };

/** The plain text of what an editor holds. The parsed document is never shown, so nothing in it loads or runs. */
export const textOf = (html: string): string => {
  const marked = html.replace(LINE_END, "$&\n").replace(PARAGRAPH_END, "$&\n\n");
  const text = new DOMParser().parseFromString(marked, "text/html").body.textContent ?? "";
  return text.replace(/\n{3,}/g, "\n\n").trim();
};

/** For an editor. The answer is text, so whatever looks like HTML in it stays visible as text. */
export const htmlOf = (answer: string): string => {
  const paragraphs = answer
    .trim()
    .replace(/[&<>]/g, (character) => ENTITIES[character])
    .split(/\n{2,}/)
    .map((paragraph) => paragraph.replace(/\n/g, "<br>"));
  // One paragraph goes into the line where the selection was.
  return paragraphs.length > 1 ? paragraphs.map((paragraph) => `<p>${paragraph}</p>`).join("") : paragraphs[0];
};

const withoutSpaces = (text: string) => text.replace(/\s+/g, "");

/** What is selected in the editor, also after the focus has left it. */
export const selectedText = (editor: EditorRefApi | null): string => {
  // Plane gives whole blocks, the browser gives exactly what is marked.
  const blocks = textOf(editor?.getSelectedText() ?? "");
  const marked = window.getSelection()?.toString().trim() ?? "";
  return marked && withoutSpaces(blocks).includes(withoutSpaces(marked)) ? marked : blocks;
};

export const isArabic = (text: string): boolean =>
  (text.match(/[؀-ۿ]/g)?.length ?? 0) > (text.match(/[a-z]/gi)?.length ?? 0);
