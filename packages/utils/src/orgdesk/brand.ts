// SPDX-License-Identifier: AGPL-3.0-only

import { useSyncExternalStore } from "react";

export type TBrandTokens = Record<`--${string}`, string>;

/** The organization's name, look and links, as `GET /api/od/branding/` answers them to anyone. */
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

let brand: TBrand = {
  product_name: "OrgDesk",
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
  const response = await fetch(`${baseUrl}/api/od/branding/`, { credentials: "omit", cache: "no-cache" });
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

/** The browser tab shows the uploaded icon, or the first letter of the product name on the main colour. */
function applyIcon({ favicon_url, product_name, tokens }: TBrand): void {
  let link = document.head.querySelector<HTMLLinkElement>("link[rel='icon']");
  if (!link) {
    link = document.createElement("link");
    link.rel = "icon";
    document.head.append(link);
  }
  link.href = favicon_url ?? letterIcon(product_name, tokens?.light["--bg-accent-primary"] ?? "#0B6B6B");
}

export function letterIcon(name: string, colour: string): string {
  const [letter = ""] = name.trim().toUpperCase();
  const safe = letter.replace(/[<&]/g, "");
  return `data:image/svg+xml,${encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="${colour}"/>` +
      `<text x="16" y="23" font-family="system-ui,sans-serif" font-size="20" font-weight="700" fill="#fff" text-anchor="middle">${safe}</text></svg>`
  )}`;
}
