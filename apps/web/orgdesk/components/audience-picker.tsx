// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Button } from "@makeplane/propel/components/button";
import {
  Combobox,
  ComboboxChip,
  ComboboxChips,
  ComboboxCollection,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxGroup,
  ComboboxGroupLabel,
  ComboboxItem,
  ComboboxList,
} from "@makeplane/propel/components/combobox";
import { Field, FieldHelperText, FieldLabelGroup } from "@makeplane/propel/components/field";
import { Icon } from "@makeplane/propel/components/icon";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { CloseOutline, GlobeOutline, HierarchyOutline, MembersOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { accessService } from "@/orgdesk/services/access.service";
import type { TEntry, TEntryKind } from "@/orgdesk/services/access.service";

type Props = {
  label: string;
  hint?: string;
  error?: string;
  value: TEntry[];
  onChange: (entries: TEntry[]) => void;
  /** What can be chosen, in the order of the list. */
  kinds: TEntryKind[];
  disabled?: boolean;
};

const ICONS: Partial<Record<TEntryKind, IconGlyph>> = {
  everyone: GlobeOutline,
  group: MembersOutline,
  department: HierarchyOutline,
};

const keyOf = ({ kind, id }: TEntry) => `${kind}:${id ?? ""}`;
const isSame = (one: TEntry, other: TEntry) => keyOf(one) === keyOf(other);

/** One field for people, groups, departments and everyone, so nobody has to know the kind before searching. */
export const OrgdeskAudiencePicker = observer(function OrgdeskAudiencePicker(props: Props) {
  const { label, hint, error, value, onChange, kinds, disabled } = props;
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const {
    getUserDetails,
    workspace: { workspaceMemberIds, isUserSuspended },
  } = useMember();
  const { data: options, error: loadError, mutate } = useSWR("od-audience-options", accessService.audienceOptions);

  const membersOf = new Map(options?.map((option) => [keyOf(option), option.members]));
  const people = (workspaceMemberIds ?? [])
    .filter((id) => !isUserSuspended(id, workspaceSlug))
    .flatMap((id): TEntry[] => {
      const person = getUserDetails(id);
      return person ? [{ kind: "person", id, label: person.display_name }] : [];
    });
  const offered: Record<TEntryKind, TEntry[]> = {
    everyone: [{ kind: "everyone", label: t("od-access:everyone") }],
    person: people,
    group: options?.filter(({ kind }) => kind === "group") ?? [],
    department: options?.filter(({ kind }) => kind === "department") ?? [],
  };
  const sections = kinds.map((kind) => ({ kind, items: offered[kind] }));

  const pictureOf = ({ kind, id, label: name }: TEntry) => {
    const glyph = ICONS[kind];
    if (glyph) return <Icon icon={glyph} tint="tertiary" />;
    return <Avatar size="xs" src={getFileURL(getUserDetails(id ?? "")?.avatar_url ?? "")} alt={name} />;
  };
  /** People are found by every name they have, not only by the one that is shown. */
  const matches = (entry: TEntry, query: string) => {
    const person = entry.kind === "person" ? getUserDetails(entry.id ?? "") : undefined;
    const names = [entry.label, person?.first_name, person?.last_name, person?.email];
    return names.join(" ").toLowerCase().includes(query.trim().toLowerCase());
  };
  const choose = (entries: TEntry[]) => {
    const added = entries.find((entry) => !value.some((one) => isSame(one, entry)));
    // Everyone includes all the others.
    onChange(added?.kind === "everyone" ? [added] : entries);
  };

  return (
    <Field disabled={disabled} invalid={!!error}>
      <FieldLabelGroup size="lg" orientation="vertical" label={label} />
      <Combobox<TEntry, true>
        multiple
        modal={false}
        items={sections}
        value={value}
        onValueChange={choose}
        itemToStringLabel={(entry) => entry.label}
        isItemEqualToValue={isSame}
        filter={matches}
        disabled={disabled}
      >
        <ComboboxChips<TEntry> size="lg" placeholder={t("od-access:type_a_name")}>
          {(entry) => (
            <ComboboxChip
              key={keyOf(entry)}
              label={entry.label}
              startContent={pictureOf(entry)}
              endContent={<MemberCount of={entry.label} ids={membersOf.get(keyOf(entry))} />}
              remove={
                <IconButton
                  variant="ghost"
                  size="xs"
                  aria-label={t("od-access:remove", { name: entry.label })}
                  icon={<Icon icon={CloseOutline} />}
                />
              }
            />
          )}
        </ComboboxChips>
        <ComboboxContent>
          {loadError && (
            <div className="flex items-center justify-between gap-2 p-2 text-body-xs-regular text-tertiary">
              {t("od-access:could_not_load")}
              <Button
                variant="ghost"
                size="sm"
                stretch="auto"
                label={t("common.retry")}
                onClick={() => void mutate()}
              />
            </div>
          )}
          <ComboboxEmpty>{t("od-access:no_match")}</ComboboxEmpty>
          <ComboboxList aria-label={label}>
            {({ kind, items }: (typeof sections)[number]) => (
              <ComboboxGroup key={kind} items={items}>
                {kind !== "everyone" && <ComboboxGroupLabel>{t(`od-access:kind.${kind}`)}</ComboboxGroupLabel>}
                <ComboboxCollection>
                  {(entry: TEntry) => (
                    <ComboboxItem
                      key={keyOf(entry)}
                      value={entry}
                      label={entry.label}
                      icon={pictureOf(entry)}
                      trailing={membersOf.get(keyOf(entry))?.length}
                    />
                  )}
                </ComboboxCollection>
              </ComboboxGroup>
            )}
          </ComboboxList>
        </ComboboxContent>
      </Combobox>
      <FieldHelperText size="lg" hint={hint} error={error} />
    </Field>
  );
});

/** How many people a group or a department has, and who they are. */
const MemberCount = observer(function MemberCount({ of: name, ids }: { of: string; ids: string[] | undefined }) {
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
