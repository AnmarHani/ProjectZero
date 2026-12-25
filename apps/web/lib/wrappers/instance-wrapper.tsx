/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
// PROJECTZERO-PATCH(W3) begin
import { API_BASE_URL } from "@plane/constants";
import { loadBrand } from "@plane/utils";
// PROJECTZERO-PATCH(W3) end
// components
import { LogoSpinner } from "@/components/common/logo-spinner";
import { MaintenanceView } from "@/components/instance"; // PROJECTZERO-PATCH(W71): without Plane's page for a new server
import { FirstSetup } from "@/projectzero/setup/first-setup"; // PROJECTZERO-PATCH(W71)
import { whenFree } from "@/projectzero/signin/busy"; // PROJECTZERO-PATCH(W112)
// hooks
import { useInstance } from "@/hooks/store/use-instance";

type TInstanceWrapper = {
  children: ReactNode;
};

const InstanceWrapper = observer(function InstanceWrapper(props: TInstanceWrapper) {
  const { children } = props;
  // store
  const { isLoading, instance, error, fetchInstanceInfo } = useInstance();

  const { isLoading: isInstanceSWRLoading, error: instanceSWRError } = useSWR(
    "INSTANCE_INFORMATION",
    async () => await whenFree(fetchInstanceInfo), // PROJECTZERO-PATCH(W112)
    { revalidateOnFocus: false }
  );

  // PROJECTZERO-PATCH(W3) begin: again when the person comes back to the tab, so a change shows without a restart
  const brand = useSWR("PROJECTZERO_BRAND", () => loadBrand(API_BASE_URL), {
    revalidateOnFocus: true,
    focusThrottleInterval: 60_000,
  });
  // Without an answer the app opens with the look it has. Trying again must not take the page away from the person.
  const isBrandLoading = brand.isLoading && !brand.error;
  // PROJECTZERO-PATCH(W3) end

  // loading state
  // PROJECTZERO-PATCH(W3): waits for the branding too
  if (((isLoading || isInstanceSWRLoading) && !instance) || isBrandLoading)
    return (
      <div className="relative flex h-screen w-full items-center justify-center">
        <LogoSpinner />
      </div>
    );

  if (instanceSWRError) return <MaintenanceView />;

  // something went wrong while in the request
  if (error && error?.status === "error") return <>{children}</>;

  // PROJECTZERO-PATCH(W71) begin: the first person comes in with the setup code
  const needsSetup = (instance as { needs_setup?: boolean } | undefined)?.needs_setup;
  if (needsSetup || instance?.is_setup_done === false) return <FirstSetup />;
  // PROJECTZERO-PATCH(W71) end

  return <>{children}</>;
});

export default InstanceWrapper;
