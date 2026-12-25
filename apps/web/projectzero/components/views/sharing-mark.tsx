/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { GlobeOutline, GroupOutline, LockOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { IProjectView } from "@plane/types";
import { sharingOf } from "./sharing";

type Props = { view: Pick<IProjectView, "pz" | "access"> };

export const SharingMark = observer(function SharingMark({ view }: Props) {
  const { t } = useTranslation();
  const sharing = sharingOf(view);
  const Icon = sharing === "audience" ? GroupOutline : sharing === "private" ? LockOutline : GlobeOutline;
  const label =
    sharing === "audience" && !view.pz?.is_mine
      ? t("pz-views:shared")
      : sharing === "private" && view.pz?.is_mine === false
        ? t("common.access.private")
        : t(`pz-views:${sharing}`);
  const hint = sharing === "audience" && view.pz?.is_mine ? t("pz-views:hint") : label;
  return (
    <Tooltip label={hint}>
      <span className="inline-flex shrink-0 text-tertiary" role="img" aria-label={label}>
        <Icon className="size-4" />
      </span>
    </Tooltip>
  );
});
