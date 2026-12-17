// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { cn, useBrand } from "@plane/utils";
import type { TBrand } from "@plane/utils";

type TBrandLogoProps = {
  height?: string | number;
  className?: string;
  /** What the logo stands on, where that does not follow the theme. */
  ground?: "light" | "dark";
  /** What stands there without a logo, in place of the product name. */
  fallback?: ReactNode;
  /** For a preview of changes that are not saved. */
  brand?: Pick<TBrand, "product_name" | "logo_light_url" | "logo_dark_url">;
};

/** The organization's logo for the theme, or the product name while there is none. */
export function OrgdeskBrandLogo({ height, className, ground, fallback, brand }: TBrandLogoProps) {
  const saved = useBrand();
  const { product_name, logo_light_url, logo_dark_url } = brand ?? saved;
  const light = logo_light_url ?? logo_dark_url;
  const dark = logo_dark_url ?? logo_light_url;
  if (!light || !dark)
    return (
      fallback ?? (
        <span className={cn("flex items-center text-h5-semibold whitespace-nowrap", className)}>{product_name}</span>
      )
    );

  const picture = cn("w-auto max-w-60 object-contain", className);
  if (ground)
    return <img src={ground === "dark" ? dark : light} alt={product_name} style={{ height }} className={picture} />;
  return (
    <>
      <img src={light} alt={product_name} style={{ height }} className={cn(picture, "dark:hidden")} />
      <img src={dark} alt={product_name} style={{ height }} className={cn(picture, "hidden dark:block")} />
    </>
  );
}
