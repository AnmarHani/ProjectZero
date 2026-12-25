// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Icon } from "@makeplane/propel/components/icon";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { AttachOutline, LockOutline, StarFilled, StarOutline } from "@makeplane/propel/icons";
import { LabelPill } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { useUser } from "@/hooks/store/user";
import { label } from "@/projectzero/i18n/label";
import { displayValue, isEmptyValue, optionsOf } from "./format";
import { STARS } from "./inputs/rating";
import { idsOf, isFileType } from "./types";
import type { TField, TFieldValue } from "./types";

type Props = { field: TField; value: TFieldValue | undefined };

/**
 * A value that is only read, for a row of a list or a cell of a table: what stands inside Plane's pill there, without
 * the pill. An empty one is nothing. A work item or a link in it cannot be opened, because the whole row is a link.
 */
export const FieldValueChip = observer(function FieldValueChip({ field, value }: Props) {
  const { currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const { getUserDetails } = useMember();
  if (isEmptyValue(value)) return null;

  const { type } = field;
  const person = type === "person" ? getUserDetails(String(value)) : undefined;
  const people = type === "people" ? idsOf(value).flatMap((id) => getUserDetails(id) ?? []) : [];
  const text = displayValue(
    field,
    value,
    currentLocale,
    currentUser?.user_timezone ?? "UTC",
    (id) => getUserDetails(id)?.display_name
  );

  if (typeof value === "object" && "error" in value)
    return (
      <Tooltip label={value.message}>
        <span tabIndex={0} aria-label={value.message}>
          {text}
        </span>
      </Tooltip>
    );
  if (type === "labels")
    return (
      <span className="flex min-w-0 items-center gap-1">
        {optionsOf(field.options, value).map((option) => (
          <LabelPill key={option.id} label={{ name: label(option.label, currentLocale), color: option.color }} />
        ))}
      </span>
    );
  if (type === "rating")
    return (
      <span className="flex shrink-0 items-center">
        <span className="sr-only">{text}</span>
        {STARS.map((star) => (
          <Icon
            key={star}
            icon={star <= Number(value) ? StarFilled : StarOutline}
            size="sm"
            tint={star <= Number(value) ? undefined : "placeholder"}
          />
        ))}
      </span>
    );

  const [option] = type === "dropdown" ? optionsOf(field.options, value) : [];
  const isPrivate = typeof value === "object" && "private" in value;
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      {person && <Avatar size="2xs" src={getFileURL(person.avatar_url)} alt={text} aria-hidden="true" />}
      {people.length > 0 && (
        <span className="flex shrink-0 -space-x-1 rtl:space-x-reverse" aria-hidden="true">
          {people.slice(0, 3).map(({ id, avatar_url, display_name }) => (
            <Avatar key={id} size="2xs" src={getFileURL(avatar_url)} alt={display_name} />
          ))}
        </span>
      )}
      {option?.color && <Swatch fill={option.color} />}
      {isFileType(type) && <Icon icon={AttachOutline} size="sm" tint="tertiary" />}
      {isPrivate && <Icon icon={LockOutline} size="sm" tint="tertiary" />}
      <bdi className="truncate">{text}</bdi>
    </span>
  );
});
