// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { DeleteOutline, EditOutline, LabelsFilled } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TSharedLabel } from "./label.service";

type Names = { name: string; otherName?: string; color: string; description: string };

export function LabelNames({ name, otherName, color, description }: Names) {
  return (
    <div className="flex min-w-0 flex-1 items-center gap-2">
      <LabelsFilled className="size-4 shrink-0" color={color} aria-hidden="true" />
      <div className="flex min-w-0 flex-1 flex-col gap-1 sm:flex-row sm:flex-wrap sm:items-baseline sm:gap-x-3">
        <bdi className="text-body-sm-medium break-words text-primary">{name}</bdi>
        {otherName && <bdi className="text-body-sm-regular break-words text-secondary">{otherName}</bdi>}
        <span className="text-body-xs-regular break-words text-tertiary sm:ms-auto">{description}</span>
      </div>
    </div>
  );
}

type Props = { label: TSharedLabel; edit: () => void; remove: () => void };

export function LabelRow({ label, edit, remove }: Props) {
  const { t } = useTranslation();
  const otherName = label.label === label.name.en ? label.name.ar : label.name.en;
  return (
    <li className="flex min-h-11 items-center gap-2 rounded-md border border-subtle-1 bg-layer-2 py-2 ps-3 pe-2">
      <LabelNames
        name={label.label}
        otherName={otherName}
        color={label.color}
        description={t("pz-labels:used", { count: label.used })}
      />
      <div className="flex shrink-0 gap-1">
        {label.can.includes("change") && (
          <IconButton
            variant="ghost"
            size="md"
            aria-label={t("pz-labels:edit")}
            icon={<Icon icon={EditOutline} />}
            onClick={edit}
          />
        )}
        {label.can.includes("delete") && (
          <IconButton
            variant="ghost"
            size="md"
            aria-label={t("pz-labels:delete")}
            icon={<Icon icon={DeleteOutline} />}
            onClick={remove}
          />
        )}
      </div>
    </li>
  );
}
