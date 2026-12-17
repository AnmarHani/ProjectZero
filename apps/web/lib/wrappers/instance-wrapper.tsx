/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
// ORGDESK-PATCH(W3) begin
import { API_BASE_URL } from "@plane/constants";
import { loadBrand } from "@plane/utils";
// ORGDESK-PATCH(W3) end
// components
import { LogoSpinner } from "@/components/common/logo-spinner";
import { InstanceNotReady, MaintenanceView } from "@/components/instance";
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
    async () => await fetchInstanceInfo(),
    { revalidateOnFocus: false }
  );

  // ORGDESK-PATCH(W3) begin: again when the person comes back to the tab, so a change shows without a restart
  const brand = useSWR("ORGDESK_BRAND", () => loadBrand(API_BASE_URL), {
    revalidateOnFocus: true,
    focusThrottleInterval: 60_000,
  });
  // Without an answer the app opens with the look it has. Trying again must not take the page away from the person.
  const isBrandLoading = brand.isLoading && !brand.error;
  // ORGDESK-PATCH(W3) end

  // loading state
  // ORGDESK-PATCH(W3): waits for the branding too
  if (((isLoading || isInstanceSWRLoading) && !instance) || isBrandLoading)
    return (
      <div className="relative flex h-screen w-full items-center justify-center">
        <LogoSpinner />
      </div>
    );

  if (instanceSWRError) return <MaintenanceView />;

  // something went wrong while in the request
  if (error && error?.status === "error") return <>{children}</>;

  // instance is not ready and setup is not done
  if (instance?.is_setup_done === false) return <InstanceNotReady />;

  return <>{children}</>;
});

export default InstanceWrapper;
