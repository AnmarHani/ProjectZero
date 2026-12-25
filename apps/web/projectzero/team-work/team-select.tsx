// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Button } from "@makeplane/propel/components/button";
import { ChevronDownOutline, GroupOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TTeam } from "./commands";
import type { TOption, TScope } from "./team-work.service";
import { useTeamOptions } from "./use-teams";

type Props = {
  scope: TScope;
  team: TTeam | null;
  onChange: (team: TTeam | null) => void;
  disabled?: boolean;
  chip?: boolean;
};

export function TeamSelect({ scope, team, onChange, disabled, chip }: Props) {
  const { t } = useTranslation();
  const { data, error, mutate } = useTeamOptions(scope);
  if (error)
    return (
      <Button variant="ghost" size="sm" stretch="auto" label={t("pz-team-work:retry")} onClick={() => void mutate()} />
    );
  if (!data || (!team && !data.length)) return null;
  const none = { id: "none", label: t("pz-team-work:no_team") };
  const label = t("pz-team-work:team");
  return (
    <Select<TOption>
      getValues={() => [none, ...data]}
      getOptionValue={(option) => option.id}
      getOptionLabel={(option) => option.label}
      getOptionDescription={(option) => option.department?.label ?? ""}
      value={team ?? none}
      onChange={(id) => onChange(data.find((option) => option.id === id) ?? null)}
      showSearch={data.length > 7}
      placeholder={label}
      pinSelected={false}
      disabled={disabled}
    >
      <Select.Trigger variant={chip ? "pill-md" : "select-ghost-md"} disabled={disabled} aria-label={label}>
        {chip && <GroupOutline aria-hidden="true" className="size-3.5 shrink-0" />}
        <bdi className="min-w-0 truncate">{team?.label ?? (chip ? label : none.label)}</bdi>
        <ChevronDownOutline aria-hidden="true" className="size-2.5 shrink-0" />
      </Select.Trigger>
    </Select>
  );
}
