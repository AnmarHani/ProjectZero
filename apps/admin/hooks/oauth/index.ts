/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TInstanceAuthenticationModes } from "@plane/types";
import { getCoreAuthenticationModesMap } from "./core";
import type { TGetAuthenticationModeProps } from "./types";

export const useAuthenticationModes = (props: TGetAuthenticationModeProps): TInstanceAuthenticationModes[] => {
  // derived values
  const authenticationModes = getCoreAuthenticationModesMap(props);

  const availableAuthenticationModes: TInstanceAuthenticationModes[] = [
    // PROJECTZERO-PATCH(A5) begin: the server has no other ways to sign in. The words are those of our own settings page
    { ...authenticationModes["passwords-login"], description: "With an email address and a password." },
    { ...authenticationModes["google"], description: "With the Google account from work." },
    // PROJECTZERO-PATCH(A5) end
  ];

  return availableAuthenticationModes;
};
