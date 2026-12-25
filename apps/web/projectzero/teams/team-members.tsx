// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import type { KeyedMutator } from "swr";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Badge } from "@makeplane/propel/components/badge";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { MoreHorizontalOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { useMember } from "@/hooks/store/use-member";
import { useReason } from "@/projectzero/components/reason-dialog";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { teamService } from "@/projectzero/services/team.service";
import type { TTeamMember } from "@/projectzero/services/team.service";
import { useReloadAccess } from "@/projectzero/store/use-access";

type Props = {
  teamId: string;
  members: TTeamMember[] | undefined;
  failed: boolean;
  reload: KeyedMutator<TTeamMember[]>;
  /** Whether the reader chooses the members and the leads. */
  choosesMembers: boolean;
  /** Called after somebody was added, removed or made lead. */
  onChanged: () => void;
};

/** The people in a team with a "Lead" mark. Whoever chooses the members adds people and makes them lead. */
export const TeamMembers = observer(function TeamMembers(props: Props) {
  const { teamId, members, failed, reload, choosesMembers, onChanged } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const reloadOwn = useReloadAccess();
  const { withReason, reasonDialog } = useReason();

  const send = async (request: (reason?: string) => Promise<void>) => {
    try {
      await withReason(request);
      onChanged();
      // Being made lead or taken out changes what one may do.
      await reloadOwn();
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-teams:page.not_saved"), message: message || t("pz-common:try_again") });
    }
    await reload();
  };

  return (
    <section className="flex flex-col gap-2" aria-label={t("members")}>
      <h2 className="text-body-sm-medium text-primary">{t("members")}</h2>
      {choosesMembers && (
        <MemberSelect
          variant="select-md"
          className="w-full max-w-sm"
          value={null}
          placeholder={t("pz-teams:page.add_people")}
          excludeIds={members?.map(({ id }) => id)}
          disabled={!members}
          onChange={(person) => void send((reason) => teamService.addMember(teamId, person, reason))}
        />
      )}
      {!members && !failed && (
        <Loader className="flex flex-col gap-2">
          <Loader.Item height="32px" width="100%" />
          <Loader.Item height="32px" width="100%" />
        </Loader>
      )}
      {failed && <p className="text-body-xs-regular text-tertiary">{t("pz-teams:page.could_not_load")}</p>}
      {members?.length === 0 && <p className="text-body-xs-regular text-tertiary">{t("pz-teams:page.nobody")}</p>}
      <ul className="flex flex-col divide-y divide-subtle">
        {members?.map(({ id, display_name, is_lead }) => (
          <li key={id} className="flex min-h-11 items-center gap-2">
            <Avatar size="sm" src={getFileURL(getUserDetails(id)?.avatar_url ?? "")} alt={display_name} />
            <span className="min-w-0 truncate text-body-xs-regular text-primary">
              <bdi>{display_name}</bdi>
            </span>
            {is_lead && <Badge variant="neutral" size="sm" label={t("pz-teams:lead")} />}
            <span className="flex-1" />
            {choosesMembers && (
              <Menu>
                <MenuTrigger
                  render={
                    <IconButton
                      variant="ghost"
                      size="sm"
                      aria-label={t("pz-teams:page.more", { name: display_name })}
                      icon={<Icon icon={MoreHorizontalOutline} />}
                    />
                  }
                />
                <MenuContent side="bottom" align="end">
                  <MenuItem
                    label={t(is_lead ? "pz-teams:page.not_lead" : "pz-teams:page.make_lead")}
                    onClick={() => void send(() => teamService.setLead(teamId, id, !is_lead))}
                  />
                  <MenuItem
                    variant="danger"
                    label={t("pz-teams:page.remove")}
                    onClick={() => void send((reason) => teamService.removeMember(teamId, id, reason))}
                  />
                </MenuContent>
              </Menu>
            )}
          </li>
        ))}
      </ul>
      {reasonDialog}
    </section>
  );
});
