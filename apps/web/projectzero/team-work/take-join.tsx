// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { MoreHorizontalOutline, UserMinusOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TTarget } from "./commands";
import { useTeamChange } from "./use-teams";

export function TakeJoin({ target, can, number }: { target: TTarget; can: string[]; number?: string }) {
  const { t } = useTranslation();
  const { run, busy } = useTeamChange(target, number);
  const action = can.includes("take") ? "take" : can.includes("join") ? "join" : null;
  if (action)
    return (
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        loading={busy}
        label={t(`pz-team-work:${action}`)}
        aria-label={number && action === "take" ? t("pz-to-resolve:take_one", { number }) : undefined}
        onClick={() => void run(action)}
      />
    );
  if (!can.includes("leave")) return null;
  return (
    <Menu>
      <MenuTrigger
        render={
          <IconButton
            variant="ghost"
            size="sm"
            disabled={busy}
            aria-label={t("aria_labels.common.more_actions")}
            icon={<Icon icon={MoreHorizontalOutline} />}
          />
        }
      />
      <MenuContent side="bottom" align="end">
        <MenuItem
          icon={<Icon icon={UserMinusOutline} />}
          label={t("pz-team-work:leave")}
          onClick={() => void run("leave")}
        />
      </MenuContent>
    </Menu>
  );
}
