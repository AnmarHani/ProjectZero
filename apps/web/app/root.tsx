/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/* oxlint-disable import/no-unassigned-import -- PROJECTZERO-PATCH(W2): fonts and styles are loaded for their effect */

import { useEffect, useState } from "react"; // PROJECTZERO-PATCH(W2)
import type { ReactNode } from "react";
import { Links, Meta, Outlet, Scripts } from "react-router";
import type { LinksFunction } from "react-router";
import { ThemeProvider, useTheme } from "next-themes";
import { FALLBACK_LANGUAGE, getDirection, useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W2)
// plane imports
// types
// assets
// PROJECTZERO-PATCH(W2): the icon comes with the branding
import globalStyles from "@/styles/globals.css?url";
import type { Route } from "./+types/root";
// components
import { LogoSpinner } from "@/components/common/logo-spinner";
// lib
import { isStaleAssetError, recoverFromStaleAsset } from "@/lib/stale-asset-error";
// local
import { CustomErrorComponent } from "./error";
// fonts
import "@fontsource-variable/inter";
import interVariableWoff2 from "@fontsource-variable/inter/files/inter-latin-wght-normal.woff2?url";
import "@fontsource/material-symbols-rounded";
import "@fontsource/ibm-plex-mono";
// PROJECTZERO-PATCH(W2) begin
import "@/projectzero/styles/index.css";
// PROJECTZERO-PATCH(W2) end

const APP_TITLE = "ProjectZero"; // PROJECTZERO-PATCH(W2): until the branding is loaded

export const links: LinksFunction = () => [
  // PROJECTZERO-PATCH(W2): no icons and no manifest, which name Plane
  { rel: "stylesheet", href: globalStyles },
  {
    rel: "preload",
    href: interVariableWoff2,
    as: "font",
    type: "font/woff2",
    crossOrigin: "anonymous",
  },
];

export function Layout({ children }: { children: ReactNode }) {
  // PROJECTZERO-PATCH(W2) begin
  // The saved language is already loaded at hydration, before a signed-in profile can change it.
  const language = useTranslation().currentLocale || FALLBACK_LANGUAGE;
  // PROJECTZERO-PATCH(W2) end
  return (
    // PROJECTZERO-PATCH(W2)
    <html lang={language} dir={getDirection(language)} suppressHydrationWarning>
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta name="theme-color" content="#fff" />
        {/* Meta info for PWA */}
        <meta name="apple-mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-status-bar-style" content="default" />
        {/* PROJECTZERO-PATCH(W2): no name here, so a phone takes the title of the page */}
        <meta name="format-detection" content="telephone=no" />
        <meta name="mobile-web-app-capable" content="yes" />
        <Meta />
        <Links />
      </head>
      <body suppressHydrationWarning>
        <div id="context-menu-portal" />
        <div id="editor-portal" />
        {/* PROJECTZERO-PATCH(W2): no theme of one's own, the colours are the organization's */}
        <ThemeProvider themes={["light", "dark", "light-contrast", "dark-contrast"]} defaultTheme="system">
          {children}
        </ThemeProvider>
        <Scripts />
      </body>
    </html>
  );
}

// PROJECTZERO-PATCH(W2) begin
export const meta: Route.MetaFunction = () => [{ title: APP_TITLE }, { name: "robots", content: "noindex, nofollow" }];
// PROJECTZERO-PATCH(W2) end

// Root stays shell-thin: in SPA mode React Router server-builds only the root route, so
// everything imported here is evaluated in Node just to prerender the fallback index.html.
// Providers, the store layer, and app chrome belong in app/layout.tsx - never import them here.
export default function Root() {
  return <Outlet />;
}

export function HydrateFallback() {
  const { resolvedTheme } = useTheme();
  // PROJECTZERO-PATCH(W2): React's first drawing is the same as the page the server sent. With the spinner in it already,
  // React threw the whole document away and began again, on every start.
  const [isHydrated, setIsHydrated] = useState(false);
  useEffect(() => setIsHydrated(true), []);

  // if we are on the server or the theme is not resolved, return an empty div
  if (!isHydrated || resolvedTheme === undefined) return <div />;

  return (
    <div className="relative flex h-screen w-full items-center justify-center bg-canvas">
      <LogoSpinner />
    </div>
  );
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  // A stale chunk failure surfaces here as React Router's own wrapper error
  // (the failed dynamic import itself never reaches a window event) - recover
  // the same way entry.client.tsx does instead of just showing the error page.
  if (import.meta.env.PROD && isStaleAssetError(error)) recoverFromStaleAsset();

  return <CustomErrorComponent error={error} />;
}
