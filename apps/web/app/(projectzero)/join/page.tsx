// SPDX-License-Identifier: AGPL-3.0-only

import { EPageTypes } from "@/helpers/authentication.helper";
import DefaultLayout from "@/layouts/default-layout";
import { AuthenticationWrapper } from "@/lib/wrappers/authentication-wrapper";
import { JoinByLink } from "@/projectzero/teams/join-by-link";
import type { Route } from "./+types/page";

/** The page behind a team's invite link, for whoever opens it, signed in or not. */
export default function JoinPage({ params: { token } }: Route.ComponentProps) {
  return (
    <DefaultLayout>
      <AuthenticationWrapper pageType={EPageTypes.PUBLIC}>
        <JoinByLink token={token} />
      </AuthenticationWrapper>
    </DefaultLayout>
  );
}
