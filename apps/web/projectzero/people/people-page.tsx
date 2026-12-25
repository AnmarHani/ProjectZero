// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { sortBy } from "lodash-es";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { ExpandableSearch } from "@makeplane/propel/components/expandable-search";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { peopleService } from "@/projectzero/services/people.service";
import type { TMemberRow, TNewInvitation } from "@/projectzero/services/people.service";
import { useAccess } from "@/projectzero/store/use-access";
import { ImportDialog } from "./import-dialog";
import { InvitationsTable } from "./invitations-table";
import { InviteDialog } from "./invite-dialog";
import { LinksDialog } from "./links-dialog";
import { nameOf, PeopleTable } from "./people-table";

type TTab = "people" | "invitations" | "deactivated";

const isHere = ({ is_active = true, pz }: TMemberRow) => is_active && !pz.deactivated_at;
const matches = (query: string, ...texts: (string | undefined)[]) =>
  texts.join(" ").toLowerCase().includes(query.trim().toLowerCase());

/** Who works here, who is invited and who left, in place of Plane's list of members. */
export function PeoplePage() {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const { can } = useAccess();
  const canManage = can("org.people.manage");
  const slug = workspaceSlug.toString();

  const people = useSWR(["pz-people", slug], () => peopleService.list(slug));
  const invitations = useSWR(canManage ? ["pz-invitations", slug] : null, () => peopleService.invitations(slug));
  const [tab, setTab] = useState<TTab>("people");
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<"invite" | "import" | null>(null);
  const [links, setLinks] = useState<TNewInvitation[]>([]);

  const everyone = sortBy(
    people.data?.filter(({ member }) => !member.is_bot),
    ({ member }) => nameOf(member).toLowerCase()
  );
  const here = people.data && everyone.filter(isHere);
  const left = people.data && everyone.filter((row) => !isHere(row));
  const rows = (tab === "deactivated" ? left : here)?.filter(({ member }) =>
    matches(query, member.first_name, member.last_name, member.display_name, member.email)
  );
  const invited = invitations.data?.filter(({ email }) => matches(query, email));
  const shown = tab === "invitations" ? invitations : people;
  const isEmpty = (tab === "invitations" ? invited : rows)?.length === 0;

  const onInvited = async (made: TNewInvitation[]) => {
    setOpen(null);
    setTab("invitations");
    setLinks(made);
    await invitations.mutate();
  };

  const body = () => {
    if (!shown.data && shown.error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-units:could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void shown.mutate(), variant: "secondary" }]}
        />
      );
    if (isEmpty)
      return (
        <EmptyStateCompact
          assetKey={query ? "search-compact" : "members"}
          title={t(query ? "pz-units:no_match" : `pz-people:empty.${tab}`)}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    if (tab === "invitations")
      return (
        <InvitationsTable
          slug={slug}
          invitations={invited}
          onChanged={() => invitations.mutate()}
          onRenewed={onInvited}
        />
      );
    return <PeopleTable slug={slug} people={rows} hasLeft={tab === "deactivated"} onChanged={() => people.mutate()} />;
  };

  const tabOf = (value: TTab, count?: number) => (
    <Tab value={value} label={`${t(`pz-people:tab.${value}`)}${count === undefined ? "" : ` ${count}`}`} />
  );

  return (
    <div className="flex flex-col gap-4">
      <SettingsHeading
        title={t("workspace_settings.settings.members.title")}
        description={t("pz-people:about")}
        control={
          <div className="flex flex-wrap items-center gap-3">
            <ExpandableSearch
              size="md"
              aria-label={t("common.search.label")}
              clearLabel={t("common.clear")}
              placeholder={t("pz-people:search")}
              value={query}
              onValueChange={setQuery}
            />
            {canManage && (
              <>
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  label={t("pz-people:import.open")}
                  onClick={() => setOpen("import")}
                />
                <Button
                  variant="primary"
                  size="md"
                  stretch="auto"
                  label={t("pz-people:invite.open")}
                  onClick={() => setOpen("invite")}
                />
              </>
            )}
          </div>
        }
      />
      {canManage && (
        <Tabs variant="underline" value={tab} onValueChange={(next: TTab) => setTab(next)}>
          <TabsList aria-label={t("workspace_settings.settings.members.title")}>
            {tabOf("people", here?.length)}
            {tabOf("invitations", invitations.data?.length)}
            {tabOf("deactivated", left?.length)}
          </TabsList>
        </Tabs>
      )}
      {body()}
      {open === "invite" && <InviteDialog slug={slug} onInvited={onInvited} onClose={() => setOpen(null)} />}
      {open === "import" && <ImportDialog slug={slug} onInvited={onInvited} onClose={() => setOpen(null)} />}
      {links.length > 0 && <LinksDialog invitations={links} onClose={() => setLinks([])} />}
    </div>
  );
}
