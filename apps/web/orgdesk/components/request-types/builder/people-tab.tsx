// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { OrgdeskAudiencePicker } from "@/orgdesk/components/audience-picker";
import { useReason } from "@/orgdesk/components/reason-dialog";
import { toBody } from "@/orgdesk/services/access.service";
import type { TEntry, TEntryKind } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { requestTypeService } from "@/orgdesk/services/request-type.service";
import { useAccess } from "@/orgdesk/store/use-access";
import type { TPeopleList } from "../types";
import type { TBuilderTabProps } from "./tabs";

const LISTS: [TPeopleList, TEntryKind[]][] = [
  ["requesters", ["everyone", "person", "group", "department"]],
  ["resolvers", ["person", "group"]],
  ["viewers", ["person", "group", "department"]],
];

/** Who can request, resolve and view. The lists are not part of the draft: a change applies at once. */
export function PeopleTab({ type, run, problems, readOnly }: TBuilderTabProps) {
  const { t, currentLocale } = useTranslation();
  const { me } = useAccess();
  const { withReason, reasonDialog } = useReason();
  const [saving, setSaving] = useState<Partial<Record<TPeopleList, TEntry[]>>>({});

  const save = async (list: TPeopleList, entries: TEntry[]) => {
    setSaving((before) => ({ ...before, [list]: entries }));
    try {
      await withReason((reason) =>
        run(() => requestTypeService.update(type.id, { people: { [list]: toBody(entries) }, reason }))
      );
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-request-types:not_changed"),
        message: message || t("od-common:try_again"),
      });
    }
    setSaving(({ [list]: _, ...others }) => others);
  };

  const notEligible = type.people.resolvers_not_eligible.map(({ display_name }) => display_name);
  const needsResolver = problems.some(({ code }) => code === "no_resolver");
  const hintOf = (list: TPeopleList) => {
    if (list !== "resolvers" || notEligible.length === 0) return t(`od-request-types:people.${list}_hint`);
    return t("od-request-types:people.not_eligible", {
      names: new Intl.ListFormat(currentLocale).format(notEligible),
      department: me?.departments.find(({ id }) => id === type.department_id)?.name.label ?? "",
    });
  };

  return (
    <div className="flex max-w-2xl flex-col gap-6 pb-10">
      <p className="text-body-xs-regular text-secondary">{t("od-request-types:people.at_once")}</p>
      {LISTS.map(([list, kinds]) => (
        <OrgdeskAudiencePicker
          key={list}
          label={t(`od-request-types:people.${list}`)}
          hint={hintOf(list)}
          error={
            list === "resolvers" && needsResolver && type.people.resolvers.length === 0
              ? t("od-request-types:problem.no_resolver")
              : undefined
          }
          kinds={kinds}
          value={saving[list] ?? type.people[list]}
          onChange={(entries) => void save(list, entries)}
          disabled={readOnly || !!saving[list]}
        />
      ))}
      {reasonDialog}
    </div>
  );
}
