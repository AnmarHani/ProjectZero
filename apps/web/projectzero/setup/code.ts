// SPDX-License-Identifier: AGPL-3.0-only

const LENGTH = 12;
const GROUP = 4;

/** What was typed as the server prints it: "ABCD-EFGH-JKLM". The letters O and I are never in a code, 0 and 1 neither. */
export const formatCode = (typed: string) =>
  typed
    .toUpperCase()
    .replace(/[^2-9A-HJ-NP-Z]/g, "")
    .slice(0, LENGTH)
    .replace(new RegExp(`(.{${GROUP}})(?=.)`, "g"), "$1-");

export const isWholeCode = (code: string) => code.replaceAll("-", "").length === LENGTH;

/** The code with dots for what is still to be typed. */
export const withDots = (code: string) => {
  const letters = code.replaceAll("-", "").padEnd(LENGTH, "•");
  return [0, GROUP, 2 * GROUP].map((at) => letters.slice(at, at + GROUP)).join("-");
};
