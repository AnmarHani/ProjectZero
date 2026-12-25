// SPDX-License-Identifier: AGPL-3.0-only

import { useRequestCommand } from "../detail/use-request";

const find = (selector: string) => document.querySelector<HTMLElement>(selector);

/** `useRequestCommand` for a button in a row. Afterwards the keyboard goes on at the row, in the group where it is now,
 * or at the list when the row is gone. */
export const useRowCommand = (number: string) =>
  useRequestCommand(() => find(`[data-request-row="${number}"] a`) ?? find("[data-request-list]"));
