/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import useSWR from "swr";
// PROJECTZERO-PATCH(A2) begin
import { API_BASE_URL } from "@plane/constants";
import { loadBrand } from "@plane/utils";
// PROJECTZERO-PATCH(A2) end
// hooks
import { useInstance } from "@/hooks/store";

export const InstanceProvider = observer(function InstanceProvider(props: React.PropsWithChildren) {
  const { children } = props;
  // store hooks
  const { fetchInstanceInfo } = useInstance();
  // fetching instance details
  useSWR("INSTANCE_DETAILS", () => fetchInstanceInfo(), {
    revalidateOnFocus: false,
    revalidateIfStale: false,
    errorRetryCount: 0,
  });

  useSWR("PROJECTZERO_BRAND", () => loadBrand(API_BASE_URL), { errorRetryCount: 0 }); // PROJECTZERO-PATCH(A2)

  return <>{children}</>;
});
