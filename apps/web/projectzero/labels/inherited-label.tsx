// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import { otherName } from "@/projectzero/i18n/state-name";
import type { TProjectLabel } from "./project-labels";
import { LabelNames } from "./row";

export function InheritedLabel({ label }: { label: TProjectLabel }) {
  const { t } = useTranslation();
  return (
    <div className="flex min-h-10 rounded-md border border-subtle-1 bg-layer-2 px-3 py-2.5">
      <LabelNames
        name={label.name}
        color={label.color}
        otherName={otherName(label.original ?? label)}
        description={
          label.from?.kind === "organization"
            ? t("pz-labels:from_organization")
            : t("pz-labels:from", { place: label.from?.label })
        }
      />
    </div>
  );
}
