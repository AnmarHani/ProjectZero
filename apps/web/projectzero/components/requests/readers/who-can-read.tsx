// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { LockOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { listOf } from "@/projectzero/components/personal-tasks/schedule";
import { isolated } from "@/projectzero/i18n/label";
import type { TRequestReaders } from "../types";
import { ReadersDrawer } from "./readers-drawer";

type Props = { readers: TRequestReaders; isSent: boolean };

/** Everyone who can read a request, by what they have to do with it. A drawer has each person with the reasons. */
export function ProjectZeroWhoCanRead({ readers, isSent }: Props) {
  const { t, currentLocale } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  return (
    <div className="flex flex-col items-start gap-1">
      <ul className="flex flex-col gap-1 text-body-xs-regular text-secondary">
        {readers.groups.map(({ kind, items }) => {
          const names = items.map(({ label, count }) => {
            const name = isolated(label);
            return count === null ? name : t("pz-new-request:readers.several", { name, n: count });
          });
          return <li key={kind}>{t(`pz-new-request:readers.${kind}`, { names: listOf(names, currentLocale) })}</li>;
        })}
        <li className="flex items-center gap-1.5 text-tertiary">
          {!readers.admins_can_read && <LockOutline className="size-3.5 shrink-0" aria-hidden="true" />}
          {t(`pz-new-request:readers.${readers.admins_can_read ? "admins" : "no_admins"}`)}
        </li>
      </ul>
      <span className="-ms-2">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          stretch="auto"
          label={t("pz-request-readers:why")}
          onClick={() => setIsOpen(true)}
        />
      </span>
      {isOpen && <ReadersDrawer readers={readers} isSent={isSent} onClose={() => setIsOpen(false)} />}
    </div>
  );
}
