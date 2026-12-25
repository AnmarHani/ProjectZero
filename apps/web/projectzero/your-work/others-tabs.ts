// SPDX-License-Identifier: AGPL-3.0-only

import { PROFILE_ADMINS_TAB, PROFILE_VIEWER_TAB } from "@plane/constants";

export const ACCESS = { key: "access", route: "access", i18n_label: "pz-access:why.tab", selected: "/access/" };

/** Another person's page has Plane's own tabs, and nothing of what is only that person's. Whoever may see why people
 * have access sees it there too. */
export const othersTabs = (isAuthorized: boolean, mayExplain: boolean) => [
  ...PROFILE_VIEWER_TAB,
  ...(isAuthorized ? PROFILE_ADMINS_TAB : []),
  ...(mayExplain ? [ACCESS] : []),
];
