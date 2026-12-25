// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useLocation } from "react-router";
import { Drawer, DrawerBody, DrawerPanel } from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  AiStar1Outline,
  AnchorLinkOutline,
  ArrowNarrowLeftOutline,
  BookClosedOutline,
  CloseOutline,
  ArrowExpandOutline,
  InfoOutline,
  CommandOutline,
  MailOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { useInstance } from "@/hooks/store/use-instance";
import { usePowerK } from "@/hooks/store/use-power-k";
import { label } from "@/projectzero/i18n/label";
import type { THelpLink } from "@/projectzero/services/help.service";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { HelpArticle } from "./article";
import { fitting } from "./fits";
import { HelpSearch } from "./search-box";
import { SupportForm } from "./support-form";
import { useHelpGroups } from "./use-help";

const ROW =
  "flex w-full items-center gap-3 rounded-md px-2 py-2 text-start text-body-sm-regular text-primary hover:bg-layer-1";
const MOST_FITTING = 4;

const Row = ({ icon, text }: { icon: IconGlyph; text: string }) => (
  <>
    <Icon icon={icon} />
    <span className="min-w-0 flex-1 truncate">{text}</span>
  </>
);

/** The help beside the page, behind the question mark. The page stays usable. */
export const HelpPanel = observer(function HelpPanel({ slug, onAbout }: { slug: string; onAbout: () => void }) {
  const { help, assistant } = useProjectZero();
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const { isOpen, view, canGoBack } = help;
  const article = typeof view === "object" ? view.article : null;
  const panel = useRef<HTMLDivElement>(null);

  // Both stand at the same side.
  useEffect(() => {
    if (isOpen) assistant.close();
  }, [isOpen, assistant]);
  useEffect(() => {
    if (assistant.open) help.close();
  }, [assistant.open, help]);

  // What was pressed goes with the view. The keyboard then stays in the panel, and Escape closes it.
  useEffect(() => {
    if (isOpen && document.activeElement === document.body) panel.current?.focus();
  }, [isOpen, view]);

  const renderLink = (link: THelpLink, className: string) => (
    <button type="button" className={className} onClick={() => help.go({ article: link.key })}>
      {link.title}
    </button>
  );

  return (
    <Drawer
      open={isOpen}
      swipeDirection={document.dir === "rtl" ? "left" : "right"}
      disablePointerDismissal
      onOpenChange={(_open, { reason, cancel }) => (reason === "swipe" ? help.close() : cancel())}
    >
      <DrawerPanel
        variant="overlay"
        side="end"
        size="sm"
        role="complementary"
        aria-label={t("pz-help:title")}
        data-prevent-outside-click
        data-own-escape
        ref={panel}
        // On a phone the keyboard would hide the articles.
        initialFocus={() =>
          (matchMedia("(pointer: fine)").matches && panel.current?.querySelector<HTMLElement>("[type=search]")) ||
          panel.current
        }
        onKeyDown={(event) => {
          if (event.key !== "Escape" || event.nativeEvent.isComposing) return;
          // What lies behind the panel closes with the same key.
          event.stopPropagation();
          help.close();
        }}
      >
        <header className="flex shrink-0 items-center gap-1">
          {canGoBack && (
            <IconButton
              variant="ghost"
              size="md"
              icon={<Icon icon={<ArrowNarrowLeftOutline className="rtl:rotate-180" />} />}
              aria-label={t("pz-setup:back")}
              onClick={help.back}
            />
          )}
          <h2 className="min-w-0 flex-1 truncate text-body-md-semibold text-primary">
            {t(view === "contact" ? "pz-help:contact" : "pz-help:title")}
          </h2>
          {article && (
            <IconButton
              variant="ghost"
              size="md"
              icon={<Icon icon={ArrowExpandOutline} />}
              aria-label={t("pz-help:as_page")}
              nativeButton={false}
              render={<Link href={`/${slug}/help/${article}/`} />}
              onClick={help.close}
            />
          )}
          <IconButton
            variant="ghost"
            size="md"
            icon={<Icon icon={CloseOutline} />}
            aria-label={t("pz-help:close")}
            onClick={help.close}
          />
        </header>
        {/* Each view begins at its top. */}
        <DrawerBody key={article ?? String(view)}>
          <div className="flex flex-col gap-5 pb-16">
            {view === "start" && <Start slug={slug} pathname={pathname} onAbout={onAbout} renderLink={renderLink} />}
            {view === "contact" && <SupportForm slug={slug} pathname={pathname} onDone={help.close} />}
            {article && (
              <HelpArticle
                articleKey={article}
                renderLink={renderLink}
                // On a phone the panel covers the page that opens.
                onLeave={() => matchMedia("(max-width: 767px)").matches && help.close()}
                whenMissing={<p className="text-body-sm-regular text-secondary">{t("pz-help:missing")}</p>}
              />
            )}
          </div>
        </DrawerBody>
      </DrawerPanel>
    </Drawer>
  );
});

type TStart = {
  slug: string;
  pathname: string;
  onAbout: () => void;
  renderLink: (link: THelpLink, className: string) => ReactNode;
};

/** Search, what fits the page, and everything the menu behind the question mark had. */
const Start = observer(function Start({ slug, pathname, onAbout, renderLink }: TStart) {
  const { t, currentLocale } = useTranslation();
  const { help, assistant } = useProjectZero();
  const { product_name, help_links } = useBrand();
  const { toggleShortcutsListModal } = usePowerK();
  const { config } = useInstance();
  const { data: groups } = useHelpGroups();
  const [typed, setTyped] = useState("");
  const fits = fitting(groups?.flatMap(({ articles }) => articles) ?? [], pathname, MOST_FITTING);
  // On a page without its own articles, those to start with.
  const offered = fits.length > 0 ? fits : (groups?.[0]?.articles.slice(0, MOST_FITTING) ?? []);

  return (
    <HelpSearch typed={typed} onType={setTyped} renderLink={renderLink}>
      {offered.length > 0 && (
        <section className="flex flex-col gap-1">
          <h3 className="text-body-xs-semibold text-secondary">
            {t(fits.length > 0 ? "pz-help:fits" : "pz-help:first")}
          </h3>
          <ul className="-mx-2 flex flex-col">
            {offered.map((link) => (
              <li key={link.key}>
                {renderLink(
                  link,
                  "block w-full rounded-md px-2 py-2 text-start text-body-sm-medium text-accent-primary hover:bg-layer-1"
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      <ul className="-mx-2 flex flex-col border-t border-subtle pt-3">
        <li>
          <Link href={`/${slug}/help/`} onClick={help.close} className={ROW}>
            <Row icon={BookClosedOutline} text={t("pz-help:all")} />
          </Link>
        </li>
        <li>
          <button type="button" onClick={() => help.go("contact")} className={ROW}>
            <Row icon={MailOutline} text={t("pz-help:contact")} />
          </button>
        </li>
        {config?.has_llm_configured && (
          <li>
            <button type="button" onClick={assistant.show} className={ROW}>
              <Row icon={AiStar1Outline} text={t("pz-assistant:ask")} />
            </button>
          </li>
        )}
        {help_links.map(({ title, url }) => (
          <li key={url + title.label}>
            <a href={url} target="_blank" rel="noreferrer" className={ROW}>
              <Row icon={AnchorLinkOutline} text={label(title, currentLocale)} />
            </a>
          </li>
        ))}
        <li>
          <button
            type="button"
            className={ROW}
            onClick={() => {
              help.close();
              toggleShortcutsListModal(true);
            }}
          >
            <Row icon={CommandOutline} text={t("keyboard_shortcuts")} />
          </button>
        </li>
        <li>
          <button type="button" onClick={onAbout} className={ROW}>
            <Row icon={InfoOutline} text={t("pz-branding:about_dialog.title", { product: product_name })} />
          </button>
        </li>
      </ul>
    </HelpSearch>
  );
});
