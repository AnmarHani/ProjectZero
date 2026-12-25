// SPDX-License-Identifier: AGPL-3.0-only

import { createContext } from "react";
import { v4 as uuidv4 } from "uuid";
import type { TFileValue } from "./types";

/** `refused` are the endings of names that no file may have. */
export type TFileLimits = { most: number; bytes: number; refused: string[] };

export const NO_LIMITS: TFileLimits = { most: 20, bytes: 25 * 1024 * 1024, refused: [] };

/** What a form allows, and how many files it holds already in all its answers. */
export const FormFiles = createContext<{ limits: TFileLimits; count: number }>({ limits: NO_LIMITS, count: 0 });

export type TFileProblem = "too_many" | "too_big" | "not_taken";

const endingOf = (name: string) =>
  name
    .replace(/[. ]+$/, "")
    .split(".")
    .at(-1)
    ?.toLowerCase() ?? "";

/** Says at once what the server would refuse. It looks into the file besides. */
export const fileProblem = ({ name, size }: Pick<File, "name" | "size">, limits: TFileLimits): TFileProblem | null => {
  if (limits.refused.includes(endingOf(name))) return "not_taken";
  return size > limits.bytes ? "too_big" : null;
};

const NEW = "new:";
/** Files that were chosen and not sent yet, by the ID that stands for them. A reload of the page forgets them. */
const chosen = new Map<string, File>();

export const choose = (file: File): TFileValue => {
  const id = `${NEW}${uuidv4()}`;
  chosen.set(id, file);
  return { id, name: file.name, size: file.size };
};
export const isUnsent = ({ id }: TFileValue) => id.startsWith(NEW);
export const chosenFile = ({ id }: TFileValue) => chosen.get(id);
export const forget = ({ id }: TFileValue) => void chosen.delete(id);

export const sizeText = (bytes: number, locale: string): string => {
  const [amount, unit] =
    bytes < 1024 * 1024 ? [Math.max(bytes / 1024, 1), "kilobyte"] : [bytes / 1024 ** 2, "megabyte"];
  return new Intl.NumberFormat(locale, {
    style: "unit",
    unit,
    unitDisplay: "short",
    maximumFractionDigits: unit === "megabyte" ? 1 : 0,
    numberingSystem: "latn",
  }).format(amount);
};
