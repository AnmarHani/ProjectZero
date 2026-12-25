// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { MenuItem } from "@makeplane/propel/components/menu";
import { ArrowDownOutline, MoveHorizontalOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { isMovable, stepOf, targetsOf } from "./tree";
import { useMoveDialog } from "./move-dialog";
import { useTree } from "./use-tree";

/** What dragging does in the tree, as entries of a menu. Nothing for what the person may not move. */
export function MoveItems({ id }: { id: string }) {
  const { t } = useTranslation();
  const open = useMoveDialog();
  const { tree, move } = useTree();
  if (!tree || !isMovable(tree, id)) return null;

  const steps = [
    // Propel's up arrow sits in a circle; the down arrow turned over matches its pair.
    { label: t("pz-places:move_up"), icon: <ArrowDownOutline className="rotate-180" />, to: stepOf(tree, id, -1) },
    { label: t("pz-places:move_down"), icon: <ArrowDownOutline />, to: stepOf(tree, id, 1) },
  ];
  const targets = targetsOf(tree, id);

  return (
    <>
      {steps.some(({ to }) => to) &&
        steps.map(({ label, icon, to }) => (
          <MenuItem
            key={label}
            icon={<Icon icon={icon} />}
            label={label}
            disabled={!to}
            onClick={() => to && void move(to)}
          />
        ))}
      {targets.length > 0 && (
        <MenuItem
          icon={<Icon icon={MoveHorizontalOutline} />}
          label={t("pz-places:move_to")}
          onClick={() => open(id)}
        />
      )}
    </>
  );
}
