// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ReactNode } from "react";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { Choice } from "../../model";

/** A choice may belong to a group with a heading, and have a second line. */
export type Option = Choice & { group?: string; about?: string };
type Common = {
  options: Option[];
  label: string;
  placeholder?: string;
  disabled?: boolean;
  isInvalid?: boolean;
  /** Also offers to leave the setting empty, under this name. */
  empty?: string;
  icon?: (option: Option) => ReactNode;
  className?: string;
  /** Text that is not in the list can be chosen too, once it passes. */
  allowTyped?: (text: string) => boolean;
};
type One = Common & { value: string | null | undefined; onChange: (id: string) => void };
type Many = Common & { values: string[]; onChange: (ids: string[]) => void };

export const without = <T,>(rows: T[], i: number) => rows.filter((_, at) => at !== i);
export const swap = <T,>(rows: T[], i: number, row: T) => rows.map((each, at) => (at === i ? row : each));

const NONE = "";
const look = (isInvalid?: boolean) => `w-full min-w-0 max-md:min-h-11 ${isInvalid ? "[&]:border-danger-strong" : ""}`;

/** One of a list. What was chosen and is gone stays, under the words for it. */
export function OneOf({
  value,
  onChange,
  options,
  label,
  placeholder,
  disabled,
  isInvalid,
  empty,
  icon,
  className,
}: One) {
  const { t } = useTranslation();
  const all = empty === undefined ? options : [{ id: NONE, name: empty }, ...options];
  const chosen =
    all.find(({ id }) => id === (value ?? NONE)) ?? (value ? { id: value, name: t("pz-flow:missing") } : null);
  return (
    <Select<Option>
      value={chosen}
      getValues={() => all}
      getOptionValue={({ id }) => id}
      getOptionLabel={({ name }) => name}
      getOptionGroup={options.some(({ group }) => group) ? ({ group }) => group : undefined}
      getOptionDescription={options.some(({ about }) => about) ? ({ about }) => about : undefined}
      getOptionIcon={icon}
      onChange={onChange}
      placeholder={label}
      showSearch={all.length > 8}
      pinSelected={false}
      contentSizing="anchor"
      disabled={disabled}
    >
      <Select.Trigger variant="select-lg" className={`${look(isInvalid)} ${className ?? ""}`}>
        <Select.Value placeholder={placeholder ?? t("pz-flow:pick.choose")} />
      </Select.Trigger>
    </Select>
  );
}

/** Several of a list. */
export function ManyOf({ values, onChange, options, label, placeholder, disabled, isInvalid, icon, allowTyped }: Many) {
  const { t } = useTranslation();
  const known = new Map(options.map((option) => [option.id, option]));
  const chosen = values.map((id) => known.get(id) ?? { id, name: allowTyped?.(id) ? id : t("pz-flow:missing") });
  const find = async ({ search = "" }: { search?: string }) => {
    const wanted = search.trim();
    const results = options.filter(({ name }) => name.toLocaleLowerCase().includes(wanted.toLocaleLowerCase()));
    const isNew = allowTyped?.(wanted) && !options.some(({ name }) => name === wanted);
    return { results: isNew ? [{ id: wanted, name: wanted }, ...results] : results };
  };
  const common = {
    multiple: true as const,
    value: chosen,
    getOptionValue: ({ id }: Option) => id,
    getOptionLabel: ({ name }: Option) => name,
    getOptionGroup: options.some(({ group }) => group) ? ({ group }: Option) => group : undefined,
    getOptionIcon: icon,
    onChange,
    placeholder: label,
    contentSizing: "anchor" as const,
    disabled,
  };
  const trigger = (
    <Select.Trigger variant="select-lg" className={look(isInvalid)}>
      <Select.Value placeholder={placeholder ?? t("pz-flow:pick.choose")} />
    </Select.Trigger>
  );
  if (allowTyped)
    return (
      <Select<Option> {...common} infinite getValues={find} searchPlaceholder={t("pz-flow:pick.search_or_type")}>
        {trigger}
      </Select>
    );
  return (
    <Select<Option> {...common} getValues={() => options} showSearch={options.length > 8}>
      {trigger}
    </Select>
  );
}
