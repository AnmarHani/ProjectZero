// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import DefaultLayout from "@/layouts/default-layout";
import { AuthenticationWrapper } from "@/lib/wrappers/authentication-wrapper";
import { Connect } from "@/projectzero/connect/connect";
import { keptQuestion } from "@/projectzero/connect/kept-question";

export const meta = () => [{ name: "robots", content: "noindex, nofollow" }];

/** An AI agent sends its person here to be let in. */
export default function ConnectPage() {
  // Read before the wrapper sends whoever is not signed in away. Sign-in leads back here without it.
  const [question] = useState(() => keptQuestion(window.location.search));
  return (
    <DefaultLayout>
      <AuthenticationWrapper>
        <Connect question={question} />
      </AuthenticationWrapper>
    </DefaultLayout>
  );
}
