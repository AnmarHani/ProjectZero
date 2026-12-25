/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// components
import { LogoSpinner } from "@/components/common/logo-spinner";
import { InstanceFailureView } from "@/components/instance/failure";
import { SetUpInTheApp } from "@/components/projectzero/set-up-in-the-app"; // PROJECTZERO-PATCH(A7)
// hooks
import { useInstance } from "@/hooks/store";
// components
import type { Route } from "./+types/page";
import { InstanceSignInForm } from "./sign-in-form";

function HomePage() {
  // store hooks
  const { instance, error } = useInstance();

  // if instance is not fetched, show loading
  if (!instance && !error) {
    return (
      <div className="flex h-screen w-full items-center justify-center">
        <LogoSpinner />
      </div>
    );
  }

  // if instance fetch fails, show failure view
  if (error) {
    return <InstanceFailureView />;
  }

  // PROJECTZERO-PATCH(A7) begin: nobody becomes the first person here
  if (instance && !instance?.is_setup_done) {
    return <SetUpInTheApp />;
  }
  // PROJECTZERO-PATCH(A7) end

  // if instance is fetched and setup is done, show sign in form
  return <InstanceSignInForm />;
}

export default observer(HomePage);

// PROJECTZERO-PATCH(A6)
export const meta: Route.MetaFunction = () => [
  { title: "Admin console" },
  { name: "description", content: "Set up this server, or sign in when nobody else can." },
];
