// SPDX-License-Identifier: AGPL-3.0-only

import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";

/** Hides all floating stickies, and says how to get them back. */
export const useHideStickies = () => {
  const { stickies: floating } = useOrgdesk();
  const { t } = useTranslation();
  return () => {
    floating.setHidden(true);
    setToast({
      type: "info",
      title: t("od-stickies:hidden_now.title"),
      message: t("od-stickies:hidden_now.text"),
      actionItems: [{ label: t("od-stickies:show_again"), onClick: () => floating.setHidden(false), primary: true }],
    });
  };
};
