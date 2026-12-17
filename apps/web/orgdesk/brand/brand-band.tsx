// SPDX-License-Identifier: AGPL-3.0-only

import { OrgdeskBrandLogo } from "@plane/blocks/icons";
import { getContrastRatio, hexToRgb, useBrand } from "@plane/utils";
import { OrgdeskSupportContact } from "@/orgdesk/support/support-contact";

const DEFAULT_COLOUR = "#0B6B6B";
const WHITE = "#FFFFFF";
const INK = "#0F0F10";

/** The organization's exact colour beside the sign-in form, above it on a phone. One of the two inks is always readable. */
export function BrandBand() {
  const { primary_color } = useBrand();
  const colour = primary_color ?? DEFAULT_COLOUR;
  const contrast = (ink: string) => getContrastRatio(hexToRgb(ink), hexToRgb(colour));
  const ink = contrast(WHITE) >= contrast(INK) ? WHITE : INK;

  return (
    <div
      className="flex w-full flex-shrink-0 items-center justify-between gap-6 px-8 py-5 md:h-full md:w-2/5 md:max-w-lg md:flex-col md:items-start md:p-10"
      style={{ backgroundColor: colour, color: ink }}
    >
      <OrgdeskBrandLogo ground={ink === WHITE ? "dark" : "light"} height={32} />
      <OrgdeskSupportContact />
    </div>
  );
}
