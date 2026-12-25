// SPDX-License-Identifier: AGPL-3.0-only

import { EPageTypes } from "@/helpers/authentication.helper";
import { AuthenticationWrapper } from "@/lib/wrappers/authentication-wrapper";
import { PublicForm } from "@/projectzero/forms/public-page";
import type { Route } from "./+types/page";

/** Whoever has the link may see it, but no search engine. */
export const meta = () => [{ name: "robots", content: "noindex, nofollow" }];

/** The page of a form, for whoever opens its link, signed in or not. */
export default function FormPage({ params: { key } }: Route.ComponentProps) {
  return (
    <AuthenticationWrapper pageType={EPageTypes.PUBLIC}>
      <PublicForm formKey={key} />
    </AuthenticationWrapper>
  );
}
