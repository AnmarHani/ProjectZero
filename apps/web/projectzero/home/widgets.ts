// SPDX-License-Identifier: AGPL-3.0-only

import { ShortcutsWidget } from "./shortcuts-widget";

/** Added to Plane's list of Home widgets, which stand at the side of the overview. The server has the same keys in `projectzero/core/home_widgets.py`. */
export const projectZeroHomeWidgets = {
  pz_shortcuts: { component: ShortcutsWidget, fullWidth: false, title: "pz-branding:home_shortcuts" },
};
