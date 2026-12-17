// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import {
  AccessAndRolesOutline,
  HierarchyOutline,
  MoreHorizontalOutline,
  UserMinusOutline,
  UserPlusOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { getFileURL, renderFormattedDate } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { AccessExplainer } from "@/orgdesk/access/access-explainer";
import type { TMemberRow } from "@/orgdesk/services/people.service";
import { useAccess } from "@/orgdesk/store/use-access";
import { AccountDialog } from "./account-dialog";
import { ManagerDialog } from "./manager-dialog";

/** More than this makes a row hard to read. The window about a person's access has them all. */
const MOST = 2;

type Props = {
  slug: string;
  people: TMemberRow[] | undefined;
  hasLeft: boolean;
  onChanged: () => Promise<unknown>;
};

export const nameOf = ({ first_name, last_name, display_name }: TMemberRow["member"]) =>
  `${first_name} ${last_name}`.trim() || display_name;

export function PeopleTable({ slug, people, hasLeft, onChanged }: Props) {
  const { t } = useTranslation();
  const { can, me } = useAccess();
  const [asked, setAsked] = useState<TMemberRow | null>(null);
  const [changing, setChanging] = useState<TMemberRow | null>(null);
  const [account, setAccount] = useState<TMemberRow | null>(null);

  const canExplain = can("org.access.manage");
  const canManage = can("org.people.manage");
  // The server tells these only to those who manage people, and to the managers of a department about its members.
  const hasDetails = people?.some(({ od }) => od.roles);

  const few = (texts: string[]) => (
    <div className="flex flex-col text-body-xs-regular text-secondary">
      {texts.slice(0, MOST).map((text) => (
        <span key={text} className="max-w-72 truncate" title={text}>
          <bdi>{text}</bdi>
        </span>
      ))}
      {texts.length > MOST && (
        <span className="text-caption-md-regular text-tertiary">
          {t("od-people:more", { count: texts.length - MOST })}
        </span>
      )}
    </div>
  );

  const columns: DataTableColumn<TMemberRow>[] = [
    {
      key: "name",
      content: t("name"),
      tdRender: ({ member }) => (
        <Link href={`/${slug}/profile/${member.id}`} className="flex max-w-72 items-center gap-2 py-1">
          <Avatar size="sm" src={getFileURL(member.avatar_url ?? "")} alt={member.display_name} />
          <span className="flex min-w-0 flex-col">
            <bdi className="truncate text-body-xs-medium text-primary">{nameOf(member)}</bdi>
            {member.email && <bdi className="truncate text-caption-md-regular text-tertiary">{member.email}</bdi>}
          </span>
        </Link>
      ),
    },
    {
      key: "manager",
      content: t("od-people:manager"),
      tdRender: ({ od }) => few(od.manager ? [od.manager.display_name] : []),
    },
    ...(hasDetails
      ? [
          {
            key: "departments",
            content: t("od-units:departments.title"),
            tdRender: ({ od }: TMemberRow) => few(od.departments?.map(({ label }) => label) ?? []),
          },
          {
            key: "roles",
            content: t("od-access:grants.roles"),
            tdRender: ({ od }: TMemberRow) =>
              few(
                od.roles?.map(({ label, place_kind, place_label }) =>
                  place_kind === "organization"
                    ? label
                    : t("od-people:role_in", { role: label, place: place_label ?? t("od-people:another_project") })
                ) ?? []
              ),
          },
          {
            key: "seen",
            content: t(hasLeft ? "od-people:left" : "od-people:last_seen"),
            tdRender: ({ od }: TMemberRow) => {
              const time = hasLeft ? od.deactivated_at : od.last_seen;
              return few([time ? (renderFormattedDate(time) ?? "") : t("od-people:never")]);
            },
          },
        ]
      : []),
    ...(canManage || (canExplain && !hasLeft)
      ? [
          {
            key: "actions",
            content: "",
            padding: "trigger" as const,
            tdRender: (row: TMemberRow) => (
              <div className="flex justify-end px-2 py-1">
                <Menu>
                  <MenuTrigger
                    render={
                      <IconButton
                        variant="ghost"
                        size="sm"
                        aria-label={t("od-units:more", { name: nameOf(row.member) })}
                        icon={<Icon icon={MoreHorizontalOutline} />}
                      />
                    }
                  />
                  <MenuContent side="bottom" align="end">
                    {canExplain && !hasLeft && (
                      <MenuItem
                        icon={<Icon icon={AccessAndRolesOutline} />}
                        label={t("od-access:why.ask")}
                        onClick={() => setAsked(row)}
                      />
                    )}
                    {canManage && !hasLeft && (
                      <MenuItem
                        icon={<Icon icon={HierarchyOutline} />}
                        label={t("od-people:change_manager")}
                        onClick={() => setChanging(row)}
                      />
                    )}
                    {canManage && !hasLeft && row.member.id !== me?.id && (
                      <MenuItem
                        variant="danger"
                        icon={<Icon icon={UserMinusOutline} />}
                        label={t("od-people:deactivate.do")}
                        onClick={() => setAccount(row)}
                      />
                    )}
                    {canManage && hasLeft && (
                      <MenuItem
                        icon={<Icon icon={UserPlusOutline} />}
                        label={t("od-people:reactivate.do")}
                        onClick={() => setAccount(row)}
                      />
                    )}
                  </MenuContent>
                </Menu>
              </div>
            ),
          },
        ]
      : []),
  ];

  return (
    <>
      <DataTable columns={columns} data={people ?? []} keyExtractor={({ id }) => id} isLoading={!people} />
      {asked && (
        <AccessExplainer
          person={{ id: asked.member.id, name: nameOf(asked.member) }}
          place={{ organization: true }}
          onClose={() => setAsked(null)}
        />
      )}
      {changing && (
        <ManagerDialog slug={slug} person={changing} onChanged={onChanged} onClose={() => setChanging(null)} />
      )}
      {account && (
        <AccountDialog
          person={account}
          action={hasLeft ? "reactivate" : "deactivate"}
          onChanged={onChanged}
          onClose={() => setAccount(null)}
        />
      )}
    </>
  );
}
