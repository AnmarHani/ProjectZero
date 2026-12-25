// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import {
  Drawer,
  DrawerBody,
  DrawerHeader,
  DrawerHeaderActions,
  DrawerPanel,
} from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { PlaceAccess } from "@/projectzero/access/place-access";
import type { TUnit, TUnitKind } from "@/projectzero/services/unit.service";
import { useAccess } from "@/projectzero/store/use-access";
import { TeamUsage } from "./team-usage";
import { UnitMemberList } from "./unit-member-list";

type Props = {
  kind: TUnitKind;
  unit: TUnit;
  onClose: () => void;
  /** Called after somebody was added or removed. */
  onChanged: () => void;
};

/** The people in one department or team, in Plane's side panel. */
export const UnitMembers = observer(function UnitMembers({ kind, unit, onClose, onChanged }: Props) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const givesRoles =
    kind === "departments" && (can("dept.access.grant", { department: unit.id }) || can("org.access.manage"));

  return (
    <Drawer open swipeDirection="right" onOpenChange={(open) => !open && onClose()}>
      <DrawerPanel variant="overlay" side="end" size="sm" aria-label={unit.name.label}>
        <DrawerHeader>
          <DrawerHeaderActions side="start">
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={t("close")}
              onClick={onClose}
              icon={<Icon icon={CloseOutline} />}
            />
          </DrawerHeaderActions>
        </DrawerHeader>
        <DrawerBody render={<div className="vertical-scrollbar scrollbar-sm" />}>
          <div className="flex flex-col gap-5 pb-6">
            <div className="flex flex-col gap-1">
              <h2 className="text-h5-medium break-words text-primary">
                <bdi>{unit.name.label}</bdi>
              </h2>
              {unit.code && <p className="text-body-xs-regular text-tertiary">{unit.code}</p>}
            </div>
            <UnitMemberList
              kind={kind}
              unitId={unit.id}
              heading={<h3 className="text-body-xs-medium text-secondary">{t("members")}</h3>}
              onChanged={onChanged}
            />
            {givesRoles && (
              <section className="border-t border-subtle pt-5" aria-label={t("pz-access:grants.roles")}>
                <PlaceAccess
                  place={{ kind: "department", id: unit.id, label: unit.name.label }}
                  heading={<h3 className="text-body-xs-medium text-secondary">{t("pz-access:grants.roles")}</h3>}
                  isNarrow
                />
              </section>
            )}
            {kind === "teams" && <TeamUsage teamId={unit.id} />}
          </div>
        </DrawerBody>
      </DrawerPanel>
    </Drawer>
  );
});
