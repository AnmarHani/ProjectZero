// SPDX-License-Identifier: AGPL-3.0-only

import { useSyncExternalStore } from "react";

export type TBrandTokens = Record<`--${string}`, string>;

/** The organization's name, look and links, as `GET /api/pz/branding/` answers them to anyone. */
export type TBrand = {
  product_name: string;
  logo_light_url: string | null;
  logo_dark_url: string | null;
  favicon_url: string | null;
  primary_color: string | null;
  tokens: { light: TBrandTokens; dark: TBrandTokens } | null;
  support: { label: string | null; target: string | null };
  help_links: { title: { en: string; ar: string; label: string }; url: string }[];
  version: number;
  app_version: string;
  source_url: string;
};

/** The name until an organization gives it another. */
export const DEFAULT_PRODUCT_NAME = "ProjectZero";

let brand: TBrand = {
  product_name: DEFAULT_PRODUCT_NAME,
  logo_light_url: null,
  logo_dark_url: null,
  favicon_url: null,
  primary_color: null,
  tokens: null,
  support: { label: null, target: null },
  help_links: [],
  version: 0,
  app_version: "",
  source_url: "",
};
const listeners = new Set<() => void>();

export const currentBrand = (): TBrand => brand;

/** Outside the stores of either app, because the web app, the console and the shared components all read it. */
export const useBrand = (): TBrand =>
  useSyncExternalStore(
    (onChange) => {
      listeners.add(onChange);
      return () => listeners.delete(onChange);
    },
    currentBrand,
    currentBrand
  );

/** Plane's texts name their product about a hundred times. The organization gives it its own name. */
export const withProductName = (text: string, productName: string = brand.product_name): string =>
  text.replace(/\bPlane\b/g, () => productName);

/** Show this brand everywhere, from now on. */
export function setBrand(next: TBrand): void {
  if (document.title === brand.product_name) document.title = next.product_name;
  brand = next;
  applyBrand(next.tokens);
  applyIcon(next);
  for (const listener of listeners) listener();
}

export async function loadBrand(baseUrl: string): Promise<TBrand> {
  // "no-cache" asks the server whether the kept answer is still right, so a change shows at once.
  const response = await fetch(`${baseUrl}/api/pz/branding/`, { credentials: "omit", cache: "no-cache" });
  if (!response.ok) throw new Error(`The branding could not be loaded: ${response.status}`);
  const loaded = (await response.json()) as TBrand;
  if (loaded.version !== brand.version || !brand.tokens) setBrand(loaded);
  return loaded;
}

/** The server computes the colours from one main colour. These two follow from them. */
const DERIVED: TBrandTokens = {
  "--bg-accent-subtle-active": "var(--border-accent-subtle)",
  "--txt-link-primary-hover": "var(--txt-accent-primary)",
};

const rule = (selector: string, tokens: TBrandTokens): string =>
  `${selector}{${Object.entries({ ...tokens, ...DERIVED })
    .map(([name, value]) => `${name}:${value}`)
    .join(";")}}`;

/**
 * Propel writes near black on its buttons in the dark theme. The server picks a main colour for white text in both
 * themes, so whatever stands on that colour is white.
 */
const ON_MAIN_COLOUR = `:root[data-theme*="dark"] .bg-accent-primary{--txt-inverse:var(--txt-on-color)}`;

/** The colours of both themes as CSS. */
export const brandCss = (tokens: NonNullable<TBrand["tokens"]>): string =>
  rule(`:root[data-theme*="light"]`, tokens.light) + rule(`:root[data-theme*="dark"]`, tokens.dark) + ON_MAIN_COLOUR;

let sheet: CSSStyleSheet | undefined;

/** One style sheet for both themes, so nothing has to run when somebody switches. */
function applyBrand(tokens: TBrand["tokens"]): void {
  if (!sheet) {
    sheet = new CSSStyleSheet();
    document.adoptedStyleSheets.push(sheet);
  }
  sheet.replaceSync(tokens ? brandCss(tokens) : "");
}

/** The product's own icon, for a browser tab. */
const PRODUCT_ICON = `data:image/svg+xml,${encodeURIComponent(
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="15" fill="#0B6B6B"/><g transform="translate(12.4 11.2) scale(.66)"><path fill="#FFFFFF" fill-rule="evenodd" d="M11.151 33.815A24.5 25.8 0 1 1 24.5 49.553V42.5A9.5 9.5 0 0 0 11.151 33.815ZM21.0 26a13.5 14.8 0 1 0 27.0 0a13.5 14.8 0 1 0 -27.0 0Z"/><rect x="9.5" y="37" width="11" height="24" rx="5.5" fill="#F6BC52"/></g></svg>'
)}`;

/** What the browser tab shows: the uploaded icon, else the uploaded logo, else the product's own icon. */
export const tabIcon = ({
  favicon_url,
  logo_light_url,
  logo_dark_url,
}: Pick<TBrand, "favicon_url" | "logo_light_url" | "logo_dark_url">): string =>
  favicon_url ?? logo_light_url ?? logo_dark_url ?? PRODUCT_ICON;

function applyIcon(next: TBrand): void {
  let link = document.head.querySelector<HTMLLinkElement>("link[rel='icon']");
  if (!link) {
    link = document.createElement("link");
    link.rel = "icon";
    document.head.append(link);
  }
  link.href = tabIcon(next);
}
