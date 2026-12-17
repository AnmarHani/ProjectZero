// SPDX-License-Identifier: AGPL-3.0-only

import { Badge } from "@makeplane/propel/components/badge";
import { useTranslation } from "@plane/i18n";
import type { TTypeSummary } from "./types";

const COLORS = { draft: "neutral", published: "success", retired: "grey" } as const;

export function StateChip({ type }: { type: TTypeSummary }) {
  const { t } = useTranslation();
  return (
    <span className="flex flex-wrap items-center gap-1.5">
      <Badge
        variant={COLORS[type.state]}
        size="sm"
        label={t(`od-request-types:state.${type.state}`, { version: type.version })}
      />
      {type.state === "published" && type.unpublished_changes && (
        <Badge variant="warning" size="sm" label={t("od-request-types:state.unpublished_changes")} />
      )}
    </span>
  );
}
