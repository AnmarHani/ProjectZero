// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { MenuItem } from "@makeplane/propel/components/menu";
import { MembersOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useAccess } from "@/projectzero/store/use-access";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { canDecideAt } from "./helpers";
import type { TPlaceTarget } from "./helpers";

/** Hook returning whether the current user may open "People and roles" for `target`. */
export function useCanOpenPeopleAndRoles(target: TPlaceTarget): boolean {
  const { me } = useAccess();
  return canDecideAt(me, target);
}

/** Entry "People and roles" for the three-dots menu of any place in the sidebar tree. */
export function PeopleAndRolesMenuItem({ target, onOpen }: { target: TPlaceTarget; onOpen?: () => void }) {
  const { t } = useTranslation();
  const { peopleAndRoles } = useProjectZero();
  const allowed = useCanOpenPeopleAndRoles(target);
  if (!allowed) return null;

  return (
    <MenuItem
      icon={<Icon icon={MembersOutline} />}
      label={t("pz-people-and-roles:menu")}
      onClick={() => {
        onOpen?.();
        peopleAndRoles.open(target);
      }}
    />
  );
}
