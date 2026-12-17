// SPDX-License-Identifier: AGPL-3.0-only

import type { TBrand } from "@plane/utils";
import { OdApiService } from "./od-api.service";

export type TLink = { title_en: string; title_ar: string; url: string };

/** `suggested_color` is there when white text cannot be read on the main colour. */
export type TBrandColours = {
  tokens: NonNullable<TBrand["tokens"]>;
  warning: "low_contrast" | null;
  suggested_color: string | null;
};

export type TBrandImage = "logo_light" | "logo_dark" | "favicon";

export type TBrandTexts = {
  product_name: string;
  primary_color: string;
  support_label: string;
  support_target: string;
  help_links: TLink[];
  home_shortcuts: TLink[];
};

export type TBrandSettings = TBrandTexts &
  TBrandColours &
  Record<`${TBrandImage}_url`, string | null> & { version: number };

/** A chosen file, or null to remove the one that is there. */
export type TBrandImages = Partial<Record<TBrandImage, File | null>>;

class BrandingService extends OdApiService {
  load = () => this.call<TBrandSettings>("get", "/settings/branding/");

  save = (texts: TBrandTexts, images: TBrandImages) => {
    const form = new FormData();
    for (const [key, value] of Object.entries(texts))
      form.append(key, typeof value === "string" ? value : JSON.stringify(value));
    for (const [key, file] of Object.entries(images)) form.append(key, file ?? "");
    return this.call<TBrandSettings>("put", "/settings/branding/", form);
  };

  /** What a colour would give. Nothing is saved. */
  colours = (primary_color: string) =>
    this.call<TBrandColours>("post", "/settings/branding/preview/", { primary_color });

  shortcuts = () => this.call<{ results: { title: string; url: string }[] }>("get", "/home/shortcuts/");
}

export const brandingService = new BrandingService();
