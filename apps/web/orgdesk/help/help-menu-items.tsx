// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { MenuItem, MenuLinkItem, MenuSeparator } from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { usePowerK } from "@/hooks/store/use-power-k";
import { label } from "@/orgdesk/i18n/label";

/** The organization's links and contact, in place of Plane's to its documentation, sales, forum and release notes. */
export const OrgdeskHelpMenuItems = observer(function OrgdeskHelpMenuItems({ onAbout }: { onAbout: () => void }) {
  const { t, currentLocale } = useTranslation();
  const { toggleShortcutsListModal } = usePowerK();
  const { product_name, help_links, support } = useBrand();
  const { target } = support;

  return (
    <>
      {help_links.map(({ title, url }) => (
        <MenuLinkItem key={url + title.label} label={label(title, currentLocale)} href={url} external />
      ))}
      {target && (
        <MenuLinkItem
          label={t("od-branding:contact", { name: support.label || target })}
          {...(target.startsWith("https://") ? { href: target, external: true } : { href: `mailto:${target}` })}
        />
      )}
      {(help_links.length > 0 || target) && <MenuSeparator />}
      <MenuItem label={t("keyboard_shortcuts")} onClick={() => toggleShortcutsListModal(true)} />
      <MenuItem label={t("od-branding:about_dialog.title", { product: product_name })} onClick={onAbout} />
    </>
  );
});
