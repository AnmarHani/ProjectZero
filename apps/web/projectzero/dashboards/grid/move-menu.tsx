// SPDX-License-Identifier: AGPL-3.0-only

import { useContext } from "react";
import type { ComponentType } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { MenuItem } from "@makeplane/propel/components/menu";
import { ArrowCollapseOutline, ArrowDownOutline, ArrowExpandOutline, TopArrowOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { ArrangeContext } from "./context";
import type { TStep } from "./layout";

const STEPS: { to: TStep; Arrow: ComponentType<{ className?: string }>; turn?: string }[] = [
  { to: "up", Arrow: TopArrowOutline },
  { to: "down", Arrow: ArrowDownOutline },
  // Plane's icons have these arrows only aslant.
  { to: "wider", Arrow: ArrowExpandOutline, turn: "rotate-45" },
  { to: "narrower", Arrow: ArrowCollapseOutline, turn: "rotate-45" },
  { to: "taller", Arrow: ArrowExpandOutline, turn: "-rotate-45" },
  { to: "shorter", Arrow: ArrowCollapseOutline, turn: "-rotate-45" },
];

/** Whether the widget that this is drawn in can be arranged here: with the right, and on a wide screen. */
export const useCanArrange = () => useContext(ArrangeContext) !== null;

/** The entries of a widget's menu that arrange it, for whoever does not drag. Nothing where it cannot be arranged. */
export function ProjectZeroMoveItems() {
  const { t } = useTranslation();
  const arrange = useContext(ArrangeContext);
  if (!arrange) return null;
  return STEPS.map(({ to, Arrow, turn }) => {
    const take = arrange.stepper(to);
    return (
      <MenuItem
        key={to}
        icon={<Icon icon={<Arrow className={turn} />} />}
        label={t(`pz-dashboard-grid:step.${to}`)}
        disabled={!take}
        onClick={() => take?.()}
      />
    );
  });
}
