// SPDX-License-Identifier: AGPL-3.0-only

import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useProjectZero } from "@/projectzero/store/use-projectzero";

/** Hides all floating stickies, and says how to get them back. */
export const useHideStickies = () => {
  const { stickies: floating } = useProjectZero();
  const { t } = useTranslation();
  return () => {
    floating.setHidden(true);
    setToast({
      type: "info",
      title: t("pz-stickies:hidden_now.title"),
      message: t("pz-stickies:hidden_now.text"),
      actionItems: [{ label: t("pz-stickies:show_again"), onClick: () => floating.setHidden(false), primary: true }],
    });
  };
};
