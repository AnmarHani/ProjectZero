// SPDX-License-Identifier: AGPL-3.0-only

import { BrandLogo } from "@plane/blocks/icons";
import { useBrand } from "@plane/utils";
import type { TBrand } from "@plane/utils";
import { ProjectZeroSupportContact } from "@/projectzero/support/support-contact";
import { DEFAULT_COLOUR, WHITE, readableInk } from "./ink";

/** The organization's exact colour beside the sign-in form, above it on a phone. `brand` is for the preview. */
export function BrandBand({ brand }: { brand?: TBrand }) {
  const saved = useBrand();
  const { primary_color, support } = brand ?? saved;
  const colour = primary_color ?? DEFAULT_COLOUR;
  const ink = readableInk(colour);

  return (
    <div
      className="flex w-full flex-shrink-0 items-center justify-between gap-6 px-8 py-5 md:h-full md:w-2/5 md:max-w-lg md:flex-col md:items-start md:p-10"
      style={{ backgroundColor: colour, color: ink }}
    >
      <BrandLogo ground={ink === WHITE ? "dark" : "light"} onColour={colour} height={36} brand={brand} />
      <ProjectZeroSupportContact support={support} />
    </div>
  );
}
