// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import useSWR from "swr";
import { Avatar } from "@makeplane/propel/components/avatar";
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
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { useMember } from "@/hooks/store/use-member";
import { PlaceAccess } from "@/orgdesk/access/place-access";
import { useReason } from "@/orgdesk/components/reason-dialog";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { unitService } from "@/orgdesk/services/unit.service";
import type { TUnit, TUnitKind } from "@/orgdesk/services/unit.service";
import { useAccess, useReloadAccess } from "@/orgdesk/store/use-access";
import { GroupUsage } from "./group-usage";

type Props = {
  kind: TUnitKind;
  unit: TUnit;
  onClose: () => void;
  /** Called after somebody was added or removed. */
  onChanged: () => void;
};

/** The people in one department or group, in Plane's side panel. */
export const UnitMembers = observer(function UnitMembers({ kind, unit, onClose, onChanged }: Props) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const { can } = useAccess();
  const reloadOwn = useReloadAccess();
  const { withReason, reasonDialog } = useReason();
  const { data, error, mutate } = useSWR(["od-unit-members", kind, unit.id], () => unitService.members(kind, unit.id));
  const givesRoles =
    kind === "departments" && (can("dept.access.grant", { department: unit.id }) || can("org.access.manage"));

  const send = async (request: (reason?: string) => Promise<void>) => {
    try {
      await withReason(request);
      onChanged();
      await reloadOwn();
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({ type: "error", title: t("od-units:not_saved"), message: message || t("od-common:try_again") });
    }
    await mutate();
  };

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
            <section className="flex flex-col gap-2" aria-label={t("members")}>
              <h3 className="text-body-xs-medium text-secondary">{t("members")}</h3>
              <MemberSelect
                variant="select-md"
                className="w-full"
                value={null}
                placeholder={t("od-units:add_person")}
                excludeIds={data?.map(({ id }) => id)}
                disabled={!data}
                onChange={(person) => void send((reason) => unitService.addMember(kind, unit.id, person, reason))}
              />
              {!data && !error && (
                <Loader className="flex flex-col gap-2">
                  <Loader.Item height="32px" width="100%" />
                  <Loader.Item height="32px" width="100%" />
                </Loader>
              )}
              {error && <p className="text-body-xs-regular text-tertiary">{t("od-units:could_not_load")}</p>}
              {data?.length === 0 && <p className="text-body-xs-regular text-tertiary">{t("od-units:nobody")}</p>}
              <ul className="flex flex-col">
                {data?.map(({ id, display_name }) => (
                  <li key={id} className="flex min-h-10 items-center gap-2">
                    <Avatar size="sm" src={getFileURL(getUserDetails(id)?.avatar_url ?? "")} alt={display_name} />
                    <span className="min-w-0 flex-1 truncate text-body-xs-regular text-primary">
                      <bdi>{display_name}</bdi>
                    </span>
                    <IconButton
                      variant="ghost"
                      size="sm"
                      aria-label={t("od-units:remove_person", { name: display_name })}
                      onClick={() => void send((reason) => unitService.removeMember(kind, unit.id, id, reason))}
                      icon={<Icon icon={CloseOutline} />}
                    />
                  </li>
                ))}
              </ul>
            </section>
            {givesRoles && (
              <section className="border-t border-subtle pt-5" aria-label={t("od-access:grants.roles")}>
                <PlaceAccess
                  place={{ kind: "department", id: unit.id, label: unit.name.label }}
                  heading={<h3 className="text-body-xs-medium text-secondary">{t("od-access:grants.roles")}</h3>}
                  isNarrow
                />
              </section>
            )}
            {kind === "groups" && <GroupUsage groupId={unit.id} />}
          </div>
        </DrawerBody>
      </DrawerPanel>
      {reasonDialog}
    </Drawer>
  );
});
