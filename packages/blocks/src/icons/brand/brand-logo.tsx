// SPDX-License-Identifier: AGPL-3.0-only

import { DEFAULT_PRODUCT_NAME, cn, useBrand } from "@plane/utils";
import type { TBrand } from "@plane/utils";
import { PRODUCT_COLOUR, ProjectZeroLogo } from "./projectzero-logo";

type TBrandLogoProps = {
  height?: string | number;
  className?: string;
  /** What the logo stands on, where that does not follow the theme. */
  ground?: "light" | "dark";
  /** The main colour, where the logo stands on it. */
  onColour?: string;
  /** For a preview of changes that are not saved. */
  brand?: Pick<TBrand, "product_name" | "logo_light_url" | "logo_dark_url">;
};

/** The organization's logo for the theme. Without one it is the product's own, beside the name if that was changed. */
export function BrandLogo({ height = 24, className, ground, onColour, brand }: TBrandLogoProps) {
  const saved = useBrand();
  const { product_name, logo_light_url, logo_dark_url } = brand ?? saved;
  const light = logo_light_url ?? logo_dark_url;
  const dark = logo_dark_url ?? logo_light_url;

  if (!light || !dark) {
    const renamed = product_name !== DEFAULT_PRODUCT_NAME;
    const own = onColour ? (onColour === PRODUCT_COLOUR ? "teal" : "ink") : ground;
    return (
      <span className={cn("flex min-w-0 items-center gap-2", className)}>
        {own ? (
          <ProjectZeroLogo ground={own} height={height} mark={renamed} />
        ) : (
          <>
            <ProjectZeroLogo ground="light" height={height} mark={renamed} className="dark:hidden" />
            <ProjectZeroLogo ground="dark" height={height} mark={renamed} className="hidden dark:block" />
          </>
        )}
        {renamed && <span className="truncate text-h5-semibold">{product_name}</span>}
      </span>
    );
  }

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
