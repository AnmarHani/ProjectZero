// SPDX-License-Identifier: AGPL-3.0-only

import { ChevronDownOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";

type TOption = { id: string; label: string };
type Props = {
  what: "department" | "team" | "project";
  options: TOption[];
  value: string | undefined;
  onChange: (id: string | undefined) => void;
};

/** One of the places whose people the reader answers for. Nothing where there is none. */
export function PlaceFilter({ what, options, value, onChange }: Props) {
  const { t } = useTranslation();
  if (!options.length) return null;
  const all = { id: "all", label: t(`pz-workload:filter.${what}`) };
  const chosen = options.find(({ id }) => id === value) ?? all;
  return (
    <Select<TOption>
      getValues={() => [all, ...options]}
      getOptionValue={(option) => option.id}
      getOptionLabel={(option) => option.label}
      value={chosen}
      onChange={(id) => onChange(options.some((option) => option.id === id) ? String(id) : undefined)}
      showSearch={options.length > 7}
      placeholder={all.label}
      pinSelected={false}
    >
      <Select.Trigger variant="pill-md" aria-label={t(`pz-workload:filter.${what}_name`, { chosen: chosen.label })}>
        <bdi className="max-w-48 min-w-0 truncate">{chosen.label}</bdi>
        <ChevronDownOutline aria-hidden="true" className="size-2.5 shrink-0" />
      </Select.Trigger>
    </Select>
  );
}
