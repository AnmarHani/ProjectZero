/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React from "react";
import { AuthRoot } from "@/components/account/auth-forms/auth-root";
import type { EAuthModes } from "@/helpers/authentication.helper";
// PROJECTZERO-PATCH(W19): Plane's customer logos are not shown
import { BrandBand } from "@/projectzero/brand/brand-band"; // PROJECTZERO-PATCH(W10)
import { AuthHeader } from "./header";

type AuthBaseProps = {
  authType: EAuthModes;
};

export function AuthBase({ authType }: AuthBaseProps) {
  return (
    // PROJECTZERO-PATCH(W10) begin: the organization's band beside the form
    <div className="flex h-screen w-screen flex-col md:flex-row">
      <BrandBand />
      <div className="relative z-10 flex min-h-0 w-full flex-1 flex-col items-center overflow-hidden overflow-y-auto px-8 pt-6 pb-10">
        <AuthHeader type={authType} hasLogo={false} />
        <AuthRoot authMode={authType} />
      </div>
    </div>
    // PROJECTZERO-PATCH(W10) end
  );
}
