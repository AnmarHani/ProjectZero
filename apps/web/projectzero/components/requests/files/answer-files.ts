// SPDX-License-Identifier: AGPL-3.0-only

import { mapValues } from "lodash-es";
import type { TAnswers } from "@/projectzero/components/forms/types";
import { asSent, filesOf } from "@/projectzero/fields/types";
import type { TFileValue } from "@/projectzero/fields/types";
import { chosenFile, isUnsent } from "@/projectzero/fields/uploads";

/** The answers with each file changed, or left out for null. */
export const changeFiles = (answers: TAnswers, change: (file: TFileValue) => TFileValue | null): TAnswers =>
  mapValues(answers, (value) => {
    const files = filesOf(value);
    if (files.length === 0) return value;
    const kept = files.flatMap((file) => change(file) ?? []);
    if (kept.length === 0) return null;
    return Array.isArray(value) ? kept : kept[0];
  });

export const filesIn = (answers: TAnswers): TFileValue[] => Object.values(answers).flatMap(filesOf);

/** A file that was chosen before the page was loaded again and never sent. */
export const isLost = (file: TFileValue) => isUnsent(file) && !chosenFile(file);

/** As the server takes the answers. It hears of a file once that was sent. */
export const forServer = (answers: TAnswers): TAnswers =>
  mapValues(
    changeFiles(answers, (file) => (isUnsent(file) ? null : file)),
    asSent
  );
