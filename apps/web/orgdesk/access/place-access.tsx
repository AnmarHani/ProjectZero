// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import type { TPlaceOption } from "@/orgdesk/services/access.service";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { PeopleAndRolesPanel } from "./people-and-roles";

type Props = {
  place: TPlaceOption;
  /** What stands above the roles table. */
  heading: ReactNode;
  isNarrow?: boolean;
};

/** Embedded "People and roles" view for a place inside department settings and the unit drawer. */
export function PlaceAccess({ place, heading, isNarrow }: Props) {
  const { peopleAndRoles } = useOrgdesk();

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">{heading}</div>
      <PeopleAndRolesPanel
        key={`${place.kind}:${place.id ?? ""}`}
        target={{ kind: place.kind, id: place.id, label: place.label }}
        compact={isNarrow}
        onOpenPlace={peopleAndRoles.open}
      />
    </div>
  );
}
