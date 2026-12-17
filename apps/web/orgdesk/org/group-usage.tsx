// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { unitService } from "@/orgdesk/services/unit.service";

/** Where a group is used, which is also what stops it from being deleted. */
export function GroupUsage({ groupId }: { groupId: string }) {
  const { t } = useTranslation();
  const { data, error } = useSWR(["od-group-usage", groupId], () => unitService.groupUsage(groupId));
  const hidden = Object.entries(data?.hidden ?? {});
  const isEmpty = data && data.uses.length === 0 && hidden.length === 0;

  return (
    <section className="flex flex-col gap-2 border-t border-subtle pt-5" aria-label={t("od-units:usage.title")}>
      <h3 className="text-body-xs-medium text-secondary">{t("od-units:usage.title")}</h3>
      {error && <p className="text-body-xs-regular text-tertiary">{t("od-units:could_not_load")}</p>}
      {isEmpty && <p className="text-body-xs-regular text-tertiary">{t("od-units:usage.nowhere")}</p>}
      <ul className="flex flex-col gap-1.5 text-body-xs-regular text-primary">
        {data?.uses.map(({ kind, place, label, role }) => (
          <li key={`${kind}:${JSON.stringify(place)}:${role}`}>
            <bdi>{label}</bdi>
            {role && <span className="text-tertiary"> · {role}</span>}
          </li>
        ))}
        {hidden.map(([kind, count]) => (
          <li key={kind} className="text-tertiary">
            {t(`od-units:usage.hidden.${kind}`, { count })}
          </li>
        ))}
      </ul>
    </section>
  );
}
