// SPDX-License-Identifier: AGPL-3.0-only

import { HideOutline, ShowOutline } from "@makeplane/propel/icons";
import type { TPowerKCommandConfig } from "@/components/power-k/core/types";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { useHideStickies } from "./use-hide-stickies";

/** "Hide floating stickies" and "Show floating stickies" in Plane's command menu, whichever fits. */
export const useStickyCommands = (): TPowerKCommandConfig[] => {
  const { stickies: floating } = useProjectZero();
  const hideAll = useHideStickies();
  const canHide = () => floating.shown().length > 0;
  const canShow = () => floating.hasRoom && floating.isHidden && floating.all().length > 0;
  return [
    {
      id: "hide_floating_stickies",
      type: "action",
      group: "general",
      i18n_title: "pz-stickies:hide",
      icon: HideOutline,
      action: hideAll,
      isEnabled: canHide,
      isVisible: canHide,
      closeOnSelect: true,
    },
    {
      id: "show_floating_stickies",
      type: "action",
      group: "general",
      i18n_title: "pz-stickies:show",
      icon: ShowOutline,
      action: () => floating.setHidden(false),
      isEnabled: canShow,
      isVisible: canShow,
      closeOnSelect: true,
    },
  ];
};
