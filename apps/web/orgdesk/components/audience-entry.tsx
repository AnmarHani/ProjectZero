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
import { accessService } from "@/orgdesk/services/access.service";
import type { TEntry, TEntryKind } from "@/orgdesk/services/access.service";

const ICONS: Partial<Record<TEntryKind, IconGlyph>> = {
  everyone: GlobeOutline,
  group: MembersOutline,
  department: HierarchyOutline,
  role: UserOutline,
};

/** Every group and department with its members, for those who put people on lists. */
export const useAudienceOptions = () => useSWR("od-audience-options", accessService.audienceOptions);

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

/** How many people a group or a department has, and who they are. */
export const MemberCount = observer(function MemberCount({ of: name, ids }: { of: string; ids: string[] | undefined }) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  if (!ids) return null;
  return (
    <Popover>
      <PopoverTrigger
        render={
          <button type="button" className="text-tertiary" aria-label={t("od-access:members_of", { name })}>
            {ids.length}
          </button>
        }
      />
      <PopoverContent side="bottom" align="start">
        <PopoverBody>
          <ul className="max-h-64 max-w-64 overflow-y-auto text-body-xs-regular text-primary">
            {ids.length === 0 && <li className="text-tertiary">{t("od-access:nobody")}</li>}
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
