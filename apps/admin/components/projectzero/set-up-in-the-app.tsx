// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { useBrand } from "@plane/utils";
import { AuthHeader } from "@/app/(all)/(home)/auth-header";

/** The console before the organization exists. It has no account yet, and nobody can make one here. */
export function SetUpInTheApp() {
  const { product_name } = useBrand();
  return (
    <>
      <AuthHeader />
      <div className="m-auto flex w-full max-w-md flex-col items-center gap-6 py-10 text-center">
        <h1 className="text-h3-semibold text-primary">Set up {product_name} first</h1>
        <p className="text-body-md-regular text-secondary">
          This console is the emergency way in, for when nobody can sign in to the app. It has no account yet. The setup
          code in the log of the server opens the app, and the setup guide there makes this account.
        </p>
        <Button
          variant="primary"
          size="lg"
          stretch="auto"
          nativeButton={false}
          render={<a href="/">Open the app</a>}
          label="Open the app"
        />
      </div>
    </>
  );
}
