// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useState } from "react";
import { isEmpty, pickBy } from "lodash-es";
import { useParams } from "next/navigation";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssue, TIssuePropertyValueErrors, TIssuePropertyValues } from "@plane/types";
import { useCreateIssueToastActions } from "@/components/issues/create-issue-toast-action-items";
import type { TIssueModalContext } from "@/components/issues/issue-modal/context";
import { inputId } from "@/orgdesk/components/forms/field-input";
import { problemOf } from "@/orgdesk/components/forms/validate";
import type { TItemValues } from "@/orgdesk/fields/types";
import { useFields } from "@/orgdesk/fields/use-fields";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { changedValues, currentValues, startValues } from "./defaults";

/**
 * The fields to fill in for an item of this project, with the values of `itemId`, the item that is changed or copied.
 * The window leaves out what the person may only read, which the item shows, and files, which need an item first.
 */
export const useWindowFields = (projectId: string | null, itemId?: string) => {
  const { fieldValues } = useOrgdesk();
  const place = projectId ? { project: projectId } : null;
  const { fields: all, isLoading, error, reload } = useFields(place);
  const editable = all.filter(({ can_edit }) => can_edit);
  const fields = editable.filter(({ type }) => type !== "file");

  // Nothing is asked about an item of a project without fields.
  const wanted = fields.length > 0 ? itemId : undefined;
  const want = useCallback(() => void (wanted && fieldValues.want(wanted)), [wanted, fieldValues]);
  useEffect(want, [want]);
  const itemValues = wanted && fieldValues.valuesOf(wanted);
  const isWaiting = !!wanted && !itemValues;
  const hasFailed = !!error || (isWaiting && fieldValues.couldNotLoad(wanted));

  return {
    fields: isWaiting ? [] : fields,
    hasFiles: editable.length > fields.length,
    itemValues: itemValues || undefined,
    isLoading: !hasFailed && (isLoading || isWaiting),
    hasFailed,
    retry: error ? reload : want,
  };
};

/** The custom fields in Plane's New work item window, in the places that Plane left for them in its context. */
export const useModalValues = (item: Partial<TIssue> = {}): Partial<TIssueModalContext> => {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { fieldValues } = useOrgdesk();
  const toastActions = useCreateIssueToastActions();
  // As the window was opened: Plane takes `sourceIssueId` away when the copy is saved.
  const [{ id: itemId, sourceIssueId }] = useState(item);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [given, setGiven] = useState<TIssuePropertyValues>({});
  const [errors, setErrors] = useState<TIssuePropertyValueErrors>({});

  const { fields, itemValues, isLoading } = useWindowFields(projectId, itemId ?? sourceIssueId);
  const start = (itemId && itemValues) || startValues(fields, itemValues);
  const values = currentValues(fields, start, given as TItemValues);
  const changes = changedValues(values, itemId ? itemValues : undefined);

  const openProject: TIssueModalContext["handleProjectEntitiesFetch"] = useCallback(
    async ({ workItemProjectId }) => setProjectId(workItemProjectId ?? null),
    []
  );

  return {
    issuePropertyValues: values,
    setIssuePropertyValues: setGiven,
    issuePropertyValueErrors: errors,
    setIssuePropertyValueErrors: setErrors,
    // Plane's Save button waits for it.
    isApplyingTemplate: isLoading,
    handleProjectEntitiesFetch: openProject,
    handlePropertyValuesValidation: () => {
      // Like the server: a field that became required later does not stand in the way of another change.
      const asked = itemId ? fields.filter(({ id }) => id in changes) : fields;
      const found = asked.map((field) => [field.id, problemOf(field, values[field.id])] as const);
      const wrong = pickBy(Object.fromEntries(found));
      setErrors(wrong);
      const [first] = Object.keys(wrong);
      if (first) setTimeout(() => document.getElementById(inputId(first))?.focus());
      return !first;
    },
    handleCreateUpdatePropertyValues: async ({ issueId, isDraft }) => {
      // A draft is in another table, which has no custom fields.
      if (isDraft) return;
      const refused = isEmpty(changes) ? {} : await fieldValues.save(issueId, changes);
      setGiven({});
      if (isEmpty(refused)) return;
      const open = toastActions({ workspaceSlug: workspaceSlug ?? "", issueId }).find(({ primary }) => primary);
      // After Plane's own message about the item, which would lie over this one.
      setTimeout(() =>
        setToast({
          type: "error",
          title: t(`od-item-fields:${itemId ? "changes_not_saved" : "not_saved"}`),
          actionItems: open && [{ ...open, label: t("od-item-fields:open") }],
        })
      );
    },
  };
};
