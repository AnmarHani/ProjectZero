// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { OrgdeskBrandLogo } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { letterIcon } from "@plane/utils";
import type { TBrand } from "@plane/utils";
import { BrandBand } from "./brand-band";
import { GROUNDS } from "./ground";
import type { TGround } from "./ground";
import { WHITE, readableInk } from "./ink";

type TShown = TBrand & { tokens: NonNullable<TBrand["tokens"]>; primary_color: string };
type TPlace = "sign_in" | "navigation" | "email" | "pdf";

const PLACES: TPlace[] = ["sign_in", "navigation", "email", "pdf"];
// Emails and PDF files are white for everyone.
const HAS_THEMES = new Set<TPlace>(["sign_in", "navigation"]);

/** The unsaved look in the four places people meet it, drawn at half size with the real parts where there are any. */
export function BrandPreview({ brand }: { brand: TShown }) {
  const { t } = useTranslation();
  const [place, setPlace] = useState<TPlace>("sign_in");
  const [chosen, setTheme] = useState<TGround>("light");
  const hasThemes = HAS_THEMES.has(place);
  const theme = hasThemes ? chosen : "light";

  return (
    <section aria-label={t("od-branding:preview.title")} className="flex flex-col gap-3">
      <Tabs
        variant="contained"
        stretch="full"
        layout="fill"
        value={place}
        onValueChange={(next: TPlace) => setPlace(next)}
      >
        <TabsList aria-label={t("od-branding:preview.title")}>
          {PLACES.map((value) => (
            <Tab key={value} value={value} label={t(`od-branding:preview.${value}`)} />
          ))}
        </TabsList>
      </Tabs>
      <div
        role="img"
        aria-label={t("od-branding:preview.picture", { place: t(`od-branding:preview.${place}`) })}
        style={{ ...GROUNDS[theme], ...brand.tokens[theme] }}
        className="overflow-hidden rounded-lg border border-subtle bg-canvas text-primary shadow-raised-100"
      >
        <div inert className="pointer-events-none flex h-[35rem] flex-col select-none [zoom:0.5]">
          {hasThemes && <BrowserTab brand={brand} />}
          {place === "sign_in" && <SignIn brand={brand} />}
          {place === "navigation" && <Navigation brand={brand} theme={theme} />}
          {place === "email" && <Email brand={brand} />}
          {place === "pdf" && <Pdf brand={brand} />}
        </div>
      </div>
      {hasThemes && (
        <Tabs variant="contained" value={chosen} onValueChange={(next: TGround) => setTheme(next)}>
          <TabsList aria-label={t("od-branding:preview.theme")}>
            <Tab value="light" label={t("od-branding:preview.light")} />
            <Tab value="dark" label={t("od-branding:preview.dark")} />
          </TabsList>
        </Tabs>
      )}
    </section>
  );
}

function BrowserTab({ brand }: { brand: TShown }) {
  const { product_name, favicon_url, tokens } = brand;
  return (
    <div className="flex shrink-0 bg-layer-2 px-4 pt-3">
      <div className="flex max-w-72 items-center gap-2 rounded-t-lg bg-surface-1 px-4 py-2.5 text-body-sm-regular">
        <img
          src={favicon_url ?? letterIcon(product_name, tokens.light["--bg-accent-primary"])}
          alt=""
          className="size-5 shrink-0 object-contain"
        />
        <span className="truncate">{product_name}</span>
      </div>
    </div>
  );
}

function SignIn({ brand }: { brand: TShown }) {
  const { t } = useTranslation();
  return (
    <div className="flex min-h-0 flex-1 flex-col bg-surface-1 md:flex-row">
      <BrandBand brand={brand} />
      <div className="flex flex-1 items-center justify-center p-10">
        <div className="flex w-full max-w-80 flex-col gap-5">
          <p className="text-h4-semibold">{t("od-common:sign_in", { product: brand.product_name })}</p>
          <Bar className="h-11 w-full border border-subtle bg-layer-2" />
          <div className="flex">
            <Button variant="primary" size="lg" stretch="full" label={t("common.continue")} />
          </div>
        </div>
      </div>
    </div>
  );
}

function Navigation({ brand, theme }: { brand: TShown; theme: TGround }) {
  const { t } = useTranslation();
  return (
    <>
      <div className="flex h-14 shrink-0 items-center justify-between gap-6 px-5">
        <OrgdeskBrandLogo brand={brand} ground={theme} height={26} className="max-w-52" />
        <Bar className="h-8 w-72 border border-subtle bg-layer-2" />
        <Bar className="size-7 rounded-full" />
      </div>
      <div className="mx-3 flex min-h-0 flex-1 rounded-t-lg border border-b-0 border-subtle bg-surface-1">
        <div className="flex w-56 flex-col gap-1 border-e border-subtle p-4 text-body-sm-medium">
          <p className="rounded-md bg-accent-subtle px-3 py-2 text-accent-primary">{t("sidebar.home")}</p>
          <p className="px-3 py-2 text-secondary">{t("sidebar.your_work")}</p>
          <p className="px-3 py-2 text-secondary">{t("sidebar.projects")}</p>
        </div>
        <div className="flex flex-1 flex-col items-start gap-5 p-8">
          <Bar className="h-6 w-56" />
          <Bar className="w-full" />
          <Bar className="w-4/5" />
          <p className="text-body-sm-medium text-link-primary underline">{t("od-branding:preview.link")}</p>
          <Button variant="primary" size="lg" stretch="auto" label={t("sidebar.new_work_item")} />
        </div>
      </div>
    </>
  );
}

function Email({ brand }: { brand: TShown }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-1 justify-center bg-canvas p-10">
      <div className="flex w-full max-w-lg flex-col items-start gap-6 rounded-lg bg-surface-1 p-10">
        <OrgdeskBrandLogo brand={brand} ground="light" height={32} />
        <p className="text-h4-semibold">{t("od-branding:preview.email_title")}</p>
        <Bar className="w-full" />
        <Bar className="w-3/4" />
        <Button variant="primary" size="lg" stretch="auto" label={t("od-branding:preview.email_button")} />
        <Bar className="mt-auto h-2 w-1/2" />
      </div>
    </div>
  );
}

function Pdf({ brand }: { brand: TShown }) {
  const { t } = useTranslation();
  const ink = readableInk(brand.primary_color);
  return (
    <div className="flex flex-1 justify-center bg-canvas px-10 pt-10">
      <div className="flex w-full max-w-xl flex-col bg-surface-1">
        <div
          className="flex items-center justify-between gap-6 px-10 py-7"
          style={{ backgroundColor: brand.primary_color, color: ink }}
        >
          <OrgdeskBrandLogo brand={brand} ground={ink === WHITE ? "dark" : "light"} height={32} />
          <span className="text-body-md-medium">{t("od-branding:preview.pdf_title")}</span>
        </div>
        <div className="flex flex-col gap-5 p-10">
          {["w-full", "w-5/6", "w-full", "w-2/3", "w-full", "w-4/5"].map((width, row) => (
            // oxlint-disable-next-line react/no-array-index-key
            <Bar key={row} className={width} />
          ))}
        </div>
      </div>
    </div>
  );
}

/** Stands for text or a field that has nothing to do with the brand. */
const Bar = ({ className }: { className: string }): ReactNode => (
  <span className={`block h-3 rounded bg-layer-3 ${className}`} />
);
