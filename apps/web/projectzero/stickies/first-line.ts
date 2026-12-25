// SPDX-License-Identifier: AGPL-3.0-only

const LINES = "p, li, h1, h2, h3, h4, h5, h6, pre, blockquote";

/** The first line that is not empty, for a folded sticky and for the name that is read out. */
export const firstLineOf = (html: string | undefined): string => {
  const { body } = new DOMParser().parseFromString(html ?? "", "text/html");
  const lines = [...body.querySelectorAll(LINES), body].map((line) => (line.textContent ?? "").trim());
  return lines.find((line) => line) ?? "";
};
