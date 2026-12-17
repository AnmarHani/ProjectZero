/** SPDX-License-Identifier: AGPL-3.0-only */

import { observer } from "mobx-react";
import { MenuItem } from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import { usePowerK } from "@/hooks/store/use-power-k";

/** The help menu, in place of Plane's links to its documentation, sales, forum and release notes. */
export const OrgdeskHelpMenuItems = observer(function OrgdeskHelpMenuItems() {
  const { t } = useTranslation();
  const { toggleShortcutsListModal } = usePowerK();

  return <MenuItem label={t("keyboard_shortcuts")} onClick={() => toggleShortcutsListModal(true)} />;
});
