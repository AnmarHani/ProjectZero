// SPDX-License-Identifier: AGPL-3.0-only

import { registerToastTranslator } from "@plane/blocks/toast";
import { onLanguage, registerCatalogueLoader, registerTextRewrite } from "@plane/i18n";
import type { TLanguage } from "@plane/i18n";
import { withProductName } from "@/orgdesk/i18n/brand";
import { setDateLanguage } from "@/orgdesk/i18n/dates";
import { translateLiteral } from "@/orgdesk/i18n/literal";
import { loadOrgdeskCatalogues } from "@/orgdesk/i18n/load";
import { BrandStore } from "./brand.store";

/** Our stores, reachable as `orgdesk` on Plane's root store. They stay when a person signs out. */
export class OrgdeskRootStore {
  brand = new BrandStore();
  /** The language of the sign-in page. */
  defaultLanguage: TLanguage = "en";

  constructor() {
    registerCatalogueLoader(loadOrgdeskCatalogues);
    onLanguage(setDateLanguage);
    registerTextRewrite((text) => withProductName(text, this.brand.productName));
    registerToastTranslator((text) => translateLiteral(text, this.brand.productName));
  }
}
