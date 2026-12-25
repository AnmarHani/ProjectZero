// SPDX-License-Identifier: AGPL-3.0-only

/** What people wrote and have not sent is kept in the tab under this name. It outlives a reload and a session that has
 * run out, but not their own signing out: someone else may use the computer next. */
export const UNSENT = "pz-unsent:";

export const forgetUnsent = () =>
  Object.keys(sessionStorage)
    .filter((name) => name.startsWith(UNSENT))
    .forEach((name) => sessionStorage.removeItem(name));
