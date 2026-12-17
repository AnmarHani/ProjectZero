// SPDX-License-Identifier: AGPL-3.0-only

import { LockOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { listOf } from "@/orgdesk/components/personal-tasks/schedule";
import type { TRequestReaders } from "../types";

/** Everyone who can read a request, by what they have to do with it. */
export function OrgdeskWhoCanRead({ readers }: { readers: TRequestReaders }) {
  const { t, currentLocale } = useTranslation();
  return (
    <ul className="flex flex-col gap-1 text-body-xs-regular text-secondary">
      {readers.groups.map(({ kind, items }) => {
        const names = items.map(({ label, count }) => {
          // Keeps a name in the other script from turning the line around.
          const name = `\u2068${label}\u2069`;
          return count === null ? name : t("od-new-request:readers.several", { name, n: count });
        });
        return <li key={kind}>{t(`od-new-request:readers.${kind}`, { names: listOf(names, currentLocale) })}</li>;
      })}
      <li className="flex items-center gap-1.5 text-tertiary">
        {!readers.admins_can_read && <LockOutline className="size-3.5 shrink-0" aria-hidden="true" />}
        {t(`od-new-request:readers.${readers.admins_can_read ? "admins" : "no_admins"}`)}
      </li>
    </ul>
  );
}
