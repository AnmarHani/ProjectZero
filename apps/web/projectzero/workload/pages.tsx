// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";

type Props = { page: number; hasNext: boolean; onChange: (page: number) => void };

/** Nothing where everything is on one page. */
export function Pages({ page, hasNext, onChange }: Props) {
  const { t } = useTranslation();
  if (!page && !hasNext) return null;
  return (
    <div className="flex gap-2">
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        label={t("pz-workload:pages.previous")}
        disabled={!page}
        onClick={() => onChange(page - 1)}
      />
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        label={t("pz-workload:pages.next")}
        disabled={!hasNext}
        onClick={() => onChange(page + 1)}
      />
    </div>
  );
}
