// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import { omit } from "lodash-es";
import { observer } from "mobx-react";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { useIssueModal } from "@/hooks/context/use-issue-modal";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import type { TAnswerErrors } from "@/projectzero/components/forms/types";
import { isEmptyValue } from "@/projectzero/fields/format";
import type { TItemValues } from "@/projectzero/fields/types";
import { FieldsNotLoaded } from "./could-not-load";
import { useWindowFields } from "./use-modal-values";

type Props = {
  projectId: string | null;
  /** What the window was opened with: an item to change, one to copy, or neither. */
  item?: Partial<TIssue>;
  isDraft: boolean;
};

const Note = ({ children }: { children: string }) => <p className="text-body-xs-regular text-tertiary">{children}</p>;

/** The custom fields of the chosen project in Plane's New work item window. Nothing for a project without any. */
export const ProjectZeroModalFields = observer(function ProjectZeroModalFields({ projectId, item, isDraft }: Props) {
  const { t } = useTranslation();
  const { handleProjectEntitiesFetch: openProject, ...modal } = useIssueModal();
  const values = modal.issuePropertyValues as TItemValues;
  const errors = modal.issuePropertyValueErrors as TAnswerErrors;
  const itemId = isDraft ? undefined : (item?.id ?? item?.sourceIssueId);
  const { fields, hasFiles, isLoading, hasFailed, retry } = useWindowFields(projectId, itemId);

  // The context checks and saves the fields of this project.
  useEffect(() => {
    void openProject({ workItemProjectId: isDraft ? null : projectId, workItemTypeId: undefined, workspaceSlug: "" });
  }, [openProject, projectId, isDraft]);

  if (!hasFailed && !isLoading && !hasFiles && fields.length === 0) return null;

  const content = () => {
    if (hasFailed) return <FieldsNotLoaded retry={retry} />;
    if (isLoading)
      return (
        <Loader className="flex flex-col gap-1.5">
          <Loader.Item width="30%" height="20px" />
          <Loader.Item height="32px" />
        </Loader>
      );
    if (isDraft) return <Note>{t("pz-item-fields:not_in_draft")}</Note>;
    return (
      <>
        {fields.map((field) => (
          <FieldInput
            key={field.id}
            field={field}
            value={values[field.id]}
            error={errors[field.id]}
            projectId={projectId ?? undefined}
            itemId={item?.id}
            onChange={(value) => {
              modal.setIssuePropertyValues((given) => ({ ...given, [field.id]: value }));
              modal.setIssuePropertyValueErrors((wrong) => omit(wrong, field.id));
            }}
          />
        ))}
        {hasFiles && !item?.id && <Note>{t("pz-item-fields:files_later")}</Note>}
      </>
    );
  };
  return (
    <section aria-label={t("pz-field-settings:title")} className="flex flex-col gap-5 pt-5">
      {content()}
    </section>
  );
});

/** Beside Plane's question whether to keep a draft. */
export function ProjectZeroDraftNote() {
  const { t } = useTranslation();
  const { issuePropertyValues } = useIssueModal();
  const isFilledIn = Object.values(issuePropertyValues as TItemValues).some((value) => !isEmptyValue(value));
  return isFilledIn && ` ${t("pz-item-fields:not_in_draft")}`;
}
