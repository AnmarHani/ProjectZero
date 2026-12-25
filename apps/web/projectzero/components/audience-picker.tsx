// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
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
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { APPROVER_ROLES } from "@/projectzero/services/access.service";
import type { TEntry, TEntryKind } from "@/projectzero/services/access.service";
import { useAwayText } from "@/projectzero/leave/use-leave";
import { AudiencePicture, MemberCount, useAudienceOptions } from "./audience-entry";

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

const keyOf = ({ kind, id }: TEntry) => `${kind}:${id ?? ""}`;
const isSame = (one: TEntry, other: TEntry) => keyOf(one) === keyOf(other);

/** One field for people, teams, departments and everyone, so nobody has to know the kind before searching. */
export const ProjectZeroAudiencePicker = observer(function ProjectZeroAudiencePicker(props: Props) {
  const { label, hint, error, value, onChange, kinds, disabled } = props;
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const {
    getUserDetails,
    workspace: { workspaceMemberIds, isUserSuspended },
  } = useMember();
  const { data: options, error: loadError, mutate } = useAudienceOptions();

  const awayText = useAwayText();
  const membersOf = new Map(options?.map((option) => [keyOf(option), option.members]));
  const countOf = new Map(options?.map((option) => [keyOf(option), option.members?.length ?? option.memberCount]));
  const people = (workspaceMemberIds ?? [])
    .filter((id) => !isUserSuspended(id, workspaceSlug))
    .flatMap((id): TEntry[] => {
      const person = getUserDetails(id);
      return person ? [{ kind: "person", id, label: person.display_name }] : [];
    });
  const offered: Record<TEntryKind, TEntry[]> = {
    everyone: [{ kind: "everyone", label: t("pz-access:everyone") }],
    role: APPROVER_ROLES.map((id) => ({ kind: "role", id, label: t(`pz-access:by_role.${id}`) })),
    person: people,
    team: options?.filter(({ kind }) => kind === "team") ?? [],
    department: options?.filter(({ kind }) => kind === "department") ?? [],
  };
  const sections = kinds.map((kind) => ({ kind, items: offered[kind] }));

  /** People are found by every name they have, not only by the one that is shown. */
  const matches = (entry: TEntry, query: string) => {
    const person = entry.kind === "person" ? getUserDetails(entry.id ?? "") : undefined;
    const names = [entry.label, person?.first_name, person?.last_name, person?.email];
    return names.join(" ").toLowerCase().includes(query.trim().toLowerCase());
  };
  const choose = (entries: TEntry[], reason: string) => {
    // Escape would empty the whole field when its list is closed. One key must not take everyone off a list.
    if (reason === "escape-key") return;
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
        onValueChange={(entries, { reason }) => choose(entries, reason)}
        // Escape closes the list and not also the window that the field is in.
        onOpenChange={(_, { reason, event }) => reason === "escape-key" && event.stopImmediatePropagation()}
        itemToStringLabel={(entry) => entry.label}
        isItemEqualToValue={isSame}
        filter={matches}
        disabled={disabled}
      >
        {/* propel cuts a chip at 150 px, too short for a department, and wants 288 px, too wide for a phone. */}
        <div className="whitespace-nowrap [&>*]:min-w-0 [&>*>div]:max-w-72 [&>*>input]:min-w-32">
          <ComboboxChips<TEntry> size="lg" placeholder={t("pz-access:type_a_name")}>
            {(entry) => (
              <ComboboxChip
                key={keyOf(entry)}
                label={entry.label}
                startContent={<AudiencePicture entry={entry} />}
                endContent={
                  entry.kind === "person" ? (
                    <span className="text-tertiary">{awayText(entry.id ?? "")}</span>
                  ) : (
                    <MemberCount of={entry.label} ids={membersOf.get(keyOf(entry))} />
                  )
                }
                remove={
                  <IconButton
                    variant="ghost"
                    size="xs"
                    aria-label={t("pz-access:remove", { name: entry.label })}
                    icon={<Icon icon={CloseOutline} />}
                  />
                }
              />
            )}
          </ComboboxChips>
        </div>
        <ComboboxContent>
          {loadError && (
            <div className="flex items-center justify-between gap-2 p-2 text-body-xs-regular text-tertiary">
              {t("pz-access:could_not_load")}
              <Button
                variant="ghost"
                size="sm"
                stretch="auto"
                label={t("common.retry")}
                onClick={() => void mutate()}
              />
            </div>
          )}
          <ComboboxEmpty>{t("pz-access:no_match")}</ComboboxEmpty>
          <ComboboxList aria-label={label}>
            {({ kind, items }: (typeof sections)[number]) => (
              <ComboboxGroup key={kind} items={items}>
                {kind !== "everyone" && <ComboboxGroupLabel>{t(`pz-access:kind.${kind}`)}</ComboboxGroupLabel>}
                <ComboboxCollection>
                  {(entry: TEntry) => (
                    <ComboboxItem
                      key={keyOf(entry)}
                      value={entry}
                      label={entry.label}
                      icon={<AudiencePicture entry={entry} />}
                      trailing={entry.kind === "person" ? awayText(entry.id ?? "") : countOf.get(keyOf(entry))}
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
