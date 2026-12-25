// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import type { TPlace } from "@/projectzero/services/access.service";
import { useAccess } from "@/projectzero/store/use-access";
import { unitService } from "@/projectzero/services/unit.service";

/** Where a team is used, which is also what stops it from being deleted. */
export function TeamUsage({ teamId, rolesOnly = false }: { teamId: string; rolesOnly?: boolean }) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const { workspaceSlug } = useParams();
  const heading = t(rolesOnly ? "pz-teams:roles" : "pz-units:usage.title");
  const href = (place: TPlace) => {
    if ("project" in place && can("project.read", place)) return `/${workspaceSlug}/projects/${place.project}/issues`;
    if (
      "department" in place &&
      (can("org.departments.manage") ||
        can("dept.members.manage", place) ||
        can("dept.settings.manage", place) ||
        can("dept.structure.manage", place))
    )
      return `/${workspaceSlug}/settings/departments/${place.department}`;
    return null;
  };
  const { data, error } = useSWR(["pz-team-usage", teamId, rolesOnly], () => unitService.teamUsage(teamId, rolesOnly));
  const hidden = Object.entries(data?.hidden ?? {});
  const isEmpty = data && data.uses.length === 0 && hidden.length === 0;

  return (
    <section className="flex flex-col gap-2 border-t border-subtle pt-5" aria-label={heading}>
      <h3 className="text-body-xs-medium text-secondary">{heading}</h3>
      {error && <p className="text-body-xs-regular text-tertiary">{t("pz-units:could_not_load")}</p>}
      {isEmpty && (
        <p className="text-body-xs-regular text-tertiary">
          {t(rolesOnly ? "pz-teams:no_roles" : "pz-units:usage.nowhere")}
        </p>
      )}
      <ul className="flex flex-col gap-1.5 text-body-xs-regular text-primary">
        {data?.uses.map(({ kind, place, label, role }) => {
          const url = href(place);
          return (
            <li key={`${kind}:${JSON.stringify(place)}:${role}`}>
              {url ? (
                <Link href={url} className="text-accent-primary hover:underline">
                  <bdi>{label}</bdi>
                </Link>
              ) : (
                <bdi>{label}</bdi>
              )}
              {role && <span className="text-tertiary"> · {role}</span>}
            </li>
          );
        })}
        {hidden.map(([kind, count]) => (
          <li key={kind} className="text-tertiary">
            {t(`pz-units:usage.hidden.${kind}`, { count })}
          </li>
        ))}
      </ul>
    </section>
  );
}
