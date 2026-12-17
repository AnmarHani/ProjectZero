// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { accessService, placeOf } from "@/orgdesk/services/access.service";
import type { TPlaceOption } from "@/orgdesk/services/access.service";
import { useReloadAccess } from "@/orgdesk/store/use-access";
import { GiveRole } from "./give-role";
import { GrantsTable } from "./grants-table";

type Props = {
  place: TPlaceOption;
  /** What stands beside the button that gives a role. */
  heading: ReactNode;
  isNarrow?: boolean;
};

/** Every role that somebody has in one place. Only for those who decide about access there. */
export function PlaceAccess({ place, heading, isNarrow }: Props) {
  const { t } = useTranslation();
  const reloadOwn = useReloadAccess();
  const where = placeOf(place);
  const { data, error, mutate } = useSWR(["od-grants", place.kind, place.id], () => accessService.grants(where));
  const [isGiving, setIsGiving] = useState(false);

  // It may be the reader's own role, and then the menus change as well.
  const reload = () => Promise.all([mutate(), reloadOwn()]);

  const body = () => {
    if (!data && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("od-access:grants.could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (data?.length === 0)
      return (
        <EmptyStateCompact
          assetKey="members"
          title={t("od-access:grants.nobody")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return <GrantsTable grants={data} onChanged={reload} isNarrow={isNarrow} />;
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {heading}
        <Button
          variant={isNarrow ? "secondary" : "primary"}
          size="md"
          stretch="auto"
          label={t("od-access:grants.add")}
          onClick={() => setIsGiving(true)}
        />
      </div>
      {body()}
      {isGiving && (
        <GiveRole
          title={t("od-access:grants.add")}
          placeType={place.kind}
          give={(entry, role, reason) => accessService.give(where, entry, role, reason)}
          onGiven={reload}
          onClose={() => setIsGiving(false)}
        />
      )}
    </div>
  );
}
