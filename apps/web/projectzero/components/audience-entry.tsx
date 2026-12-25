// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import useSWR from "swr";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Icon } from "@makeplane/propel/components/icon";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { GlobeOutline, HierarchyOutline, MembersOutline, UserOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { label } from "@/projectzero/i18n/label";
import { accessService } from "@/projectzero/services/access.service";
import type { TEntry, TEntryKind } from "@/projectzero/services/access.service";
import type { TMe } from "@/projectzero/services/me.service";
import { teamService } from "@/projectzero/services/team.service";
import { unitService } from "@/projectzero/services/unit.service";
import { useAccess } from "@/projectzero/store/use-access";

const ICONS: Partial<Record<TEntryKind, IconGlyph>> = {
  everyone: GlobeOutline,
  team: MembersOutline,
  department: HierarchyOutline,
  role: UserOutline,
};

const DECIDES = new Set(["org.access.manage", "dept.access.grant", "dept.types.manage", "project.access.grant"]);

/** A team or department offered in the audience picker. Ordinary people get counts instead of member lists. */
export type TAudienceChoice = TEntry & {
  kind: "team" | "department";
  id: string;
  members?: string[];
  memberCount?: number;
};

const mayListAll = (me: TMe): boolean =>
  [
    ...me.permissions.organization,
    ...Object.values(me.permissions.departments).flat(),
    ...Object.values(me.permissions.projects).flat(),
  ].some((permission) => DECIDES.has(permission));

async function ownAudienceOptions(locale: string): Promise<TAudienceChoice[]> {
  const [teams, departments] = await Promise.all([teamService.own(), unitService.list("departments")]);
  return [
    ...teams.map(
      (team): TAudienceChoice => ({
        kind: "team",
        id: team.id,
        label: label(team.name, locale),
        memberCount: team.member_count,
      })
    ),
    ...departments.map(
      (department): TAudienceChoice => ({
        kind: "department",
        id: department.id,
        label: label(department.name, locale),
        memberCount: department.member_count,
      })
    ),
  ];
}

/**
 * Teams and departments for the audience picker. People who manage access get all of them with member lists; everyone
 * else gets the teams they are in and the departments they belong to.
 */
export function useAudienceOptions() {
  const { currentLocale } = useTranslation();
  const { me } = useAccess();
  const all = !!me && mayListAll(me);
  return useSWR<TAudienceChoice[]>(
    me ? ["pz-audience-options", me.id, all ? "all" : `own:${currentLocale}`] : null,
    () => (all ? accessService.audienceOptions() : ownAudienceOptions(currentLocale))
  );
}

/** The picture of a person, or the sign for what kind of audience it is. */
export const AudiencePicture = observer(function AudiencePicture({ entry }: { entry: TEntry }) {
  const { getUserDetails } = useMember();
  const glyph = ICONS[entry.kind];
  if (glyph) return <Icon icon={glyph} tint="tertiary" />;
  return <Avatar size="xs" src={getFileURL(getUserDetails(entry.id ?? "")?.avatar_url ?? "")} alt={entry.label} />;
});

/** One line of an audience in a table. */
export function AudienceEntry({ entry }: { entry: TEntry }) {
  const { data: options } = useAudienceOptions();
  const members = options?.find(({ kind, id }) => kind === entry.kind && id === entry.id)?.members;
  return (
    <span className="flex items-center gap-2">
      <AudiencePicture entry={entry} />
      <bdi>{entry.label}</bdi>
      <MemberCount of={entry.label} ids={members} />
    </span>
  );
}

/** How many people a team or a department has, and who they are. */
export const MemberCount = observer(function MemberCount({ of: name, ids }: { of: string; ids: string[] | undefined }) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  if (!ids) return null;
  return (
    <Popover>
      <PopoverTrigger
        render={
          <button type="button" className="text-tertiary" aria-label={t("pz-access:members_of", { name })}>
            {ids.length}
          </button>
        }
      />
      <PopoverContent side="bottom" align="start">
        <PopoverBody>
          <ul className="max-h-64 max-w-64 overflow-y-auto text-body-xs-regular text-primary">
            {ids.length === 0 && <li className="text-tertiary">{t("pz-access:nobody")}</li>}
            {ids.map((id) => (
              <li key={id} className="truncate py-0.5">
                <bdi>{getUserDetails(id)?.display_name}</bdi>
              </li>
            ))}
          </ul>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
});
