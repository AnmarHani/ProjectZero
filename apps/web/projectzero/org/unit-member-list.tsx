// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { useMember } from "@/hooks/store/use-member";
import { useReason } from "@/projectzero/components/reason-dialog";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { unitService } from "@/projectzero/services/unit.service";
import type { TUnitKind } from "@/projectzero/services/unit.service";
import { useReloadAccess } from "@/projectzero/store/use-access";

type Props = {
  kind: TUnitKind;
  unitId: string;
  heading: ReactNode;
  /** Called after somebody was added or removed. */
  onChanged: () => void;
};

/** The people in one department or team, with a field to add one and a button to take each out. Only for who chooses
 * them: the server answers the list to nobody else. */
export const UnitMemberList = observer(function UnitMemberList({ kind, unitId, heading, onChanged }: Props) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const reloadOwn = useReloadAccess();
  const { withReason, reasonDialog } = useReason();
  const { data, error, mutate } = useSWR(["pz-unit-members", kind, unitId], () => unitService.members(kind, unitId));

  const send = async (request: (reason?: string) => Promise<void>) => {
    try {
      await withReason(request);
      onChanged();
      await reloadOwn();
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-units:not_saved"), message: message || t("pz-common:try_again") });
    }
    await mutate();
  };

  return (
    <section className="flex flex-col gap-2" aria-label={t("members")}>
      {heading}
      <MemberSelect
        variant="select-md"
        className="w-full"
        value={null}
        placeholder={t("pz-units:add_person")}
        excludeIds={data?.map(({ id }) => id)}
        disabled={!data}
        onChange={(person) => void send((reason) => unitService.addMember(kind, unitId, person, reason))}
      />
      {!data && !error && (
        <Loader className="flex flex-col gap-2">
          <Loader.Item height="32px" width="100%" />
          <Loader.Item height="32px" width="100%" />
        </Loader>
      )}
      {error && <p className="text-body-xs-regular text-tertiary">{t("pz-units:could_not_load")}</p>}
      {data?.length === 0 && <p className="text-body-xs-regular text-tertiary">{t("pz-units:nobody")}</p>}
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
              aria-label={t("pz-units:remove_person", { name: display_name })}
              onClick={() => void send((reason) => unitService.removeMember(kind, unitId, id, reason))}
              icon={<Icon icon={CloseOutline} />}
            />
          </li>
        ))}
      </ul>
      {reasonDialog}
    </section>
  );
});
