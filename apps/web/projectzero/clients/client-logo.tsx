// SPDX-License-Identifier: AGPL-3.0-only

import { CustomersOutline } from "@makeplane/propel/icons";
import { cn, getFileURL } from "@plane/utils";
import type { TClientSummary } from "@/projectzero/services/clients.service";

const SIZES = { sm: "size-6", lg: "size-12" };

/** The client's logo, or a neutral mark without one. The name always stands beside it, so it says nothing itself. */
export function ClientLogo({ client, size = "sm" }: { client: TClientSummary; size?: keyof typeof SIZES }) {
  const box = cn("flex shrink-0 items-center justify-center overflow-hidden rounded-md", SIZES[size]);
  if (client.logo_url)
    return (
      <span className={cn(box, "bg-layer-1")}>
        <img src={getFileURL(client.logo_url)} alt="" className="size-full object-contain" />
      </span>
    );
  return (
    <span className={cn(box, "bg-layer-2 text-tertiary")} aria-hidden="true">
      <CustomersOutline className={size === "lg" ? "size-6" : "size-3.5"} />
    </span>
  );
}
