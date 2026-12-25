/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useId, useState } from "react";
import { observer } from "mobx-react";
import { FormProvider, useForm } from "react-hook-form";
// plane imports
import { useTranslation } from "@plane/i18n";
import { setToast } from "@plane/blocks/toast";
import { EFileAssetType } from "@plane/types";
// components
import ProjectCommonAttributes from "@/components/project/create/common-attributes";
import ProjectCreateHeader from "@/components/project/create/header";
import ProjectCreateButtons from "@/components/project/create/project-create-buttons";
// hooks
import { getCoverImageType, uploadCoverImage } from "@/helpers/cover-image.helper";
import { useProject } from "@/hooks/store/use-project";
import { usePlatformOS } from "@/hooks/use-platform-os";
// plane web types
import type { TProject } from "@plane/types";
import { ProjectAttributes } from "./attributes";
import { getProjectFormValues } from "./utils";
// PROJECTZERO-PATCH(W5) begin
import { isList, NewProjectPlace } from "@/projectzero/places/new-project";
// PROJECTZERO-PATCH(W5) end
// PROJECTZERO-PATCH(WT4) begin
import { useInProjectForm } from "@/projectzero/templates/project/use-in-project-form";
import type { TNewPlace } from "@/projectzero/services/place.service";
import type { TRun } from "@/projectzero/services/template.service";
// PROJECTZERO-PATCH(WT4) end
import { useNewProjectClients } from "@/projectzero/clients/new-project-clients"; // PROJECTZERO-PATCH(W85)

export type TCreateProjectFormProps = {
  setToFavorite?: boolean;
  workspaceSlug: string;
  onClose: () => void;
  handleNextStep: (projectId: string) => void;
  data?: Partial<TProject>;
  templateId?: string;
  // PROJECTZERO-PATCH(WT4) begin
  place?: TNewPlace;
  onUsed?: (run: TRun) => void;
  onSubmitting: (value: boolean) => void;
  // PROJECTZERO-PATCH(WT4) end
  updateCoverImageStatus: (projectId: string, coverImage: string) => Promise<void>;
};

export const CreateProjectForm = observer(function CreateProjectForm(props: TCreateProjectFormProps) {
  const { setToFavorite, workspaceSlug, data, onClose, handleNextStep, updateCoverImageStatus } = props;
  // store
  const { t } = useTranslation();
  const { addProjectToFavorites, createProject, updateProject } = useProject();
  // states
  const [shouldAutoSyncIdentifier, setShouldAutoSyncIdentifier] = useState(true);
  // form info
  const methods = useForm<TProject>({
    defaultValues: { ...getProjectFormValues(), ...data },
    reValidateMode: "onChange",
  });
  const { handleSubmit, reset, setValue } = methods;
  const { isMobile } = usePlatformOS();
  // ties the pinned action row (outside the form) to the form
  const formId = useId();
  const handleAddToFavorites = (projectId: string) => {
    if (!workspaceSlug) return;

    addProjectToFavorites(workspaceSlug.toString(), projectId).catch(() => {
      setToast({
        type: "error",
        title: t("toast.error"),
        message: t("failed_to_remove_project_from_favorites"),
      });
    });
  };

  // PROJECTZERO-PATCH(WT4) begin
  const template = useInProjectForm({
    methods,
    workspaceSlug,
    formId,
    onClose,
    place: props.place,
    templateId: props.templateId,
    onUsed: props.onUsed,
    favorite: setToFavorite ? handleAddToFavorites : undefined,
    onSubmitting: props.onSubmitting,
  });
  const frozen = template.active && template.frozen;
  // PROJECTZERO-PATCH(WT4) end
  const clients = useNewProjectClients(!template.active && !isList(data ?? {})); // PROJECTZERO-PATCH(W85)

  const onSubmit = async (formData: Partial<TProject>) => {
    // Upper case identifier
    formData.identifier = formData.identifier?.toUpperCase();
    const coverImage = formData.cover_image_url;
    let uploadedAssetUrl: string | null = null;

    if (coverImage) {
      const imageType = getCoverImageType(coverImage);

      if (imageType === "local_static") {
        try {
          uploadedAssetUrl = await uploadCoverImage(coverImage, {
            workspaceSlug: workspaceSlug.toString(),
            entityIdentifier: "",
            entityType: EFileAssetType.PROJECT_COVER,
            isUserAsset: false,
          });
        } catch (error) {
          console.error("Error uploading cover image:", error);
          setToast({
            type: "error",
            title: t("toast.error"),
            message: error instanceof Error ? error.message : "Failed to upload cover image",
          });
          return Promise.reject(error);
        }
      } else {
        formData.cover_image = coverImage;
        formData.cover_image_asset = null;
      }
    }

    return createProject(workspaceSlug.toString(), formData)
      .then(async (res) => {
        if (uploadedAssetUrl) {
          await updateCoverImageStatus(res.id, uploadedAssetUrl);
          await updateProject(workspaceSlug.toString(), res.id, { cover_image_url: uploadedAssetUrl });
        } else if (coverImage && coverImage.startsWith("http")) {
          await updateCoverImageStatus(res.id, coverImage);
          await updateProject(workspaceSlug.toString(), res.id, { cover_image_url: coverImage });
        }
        await clients.save(res.id); // PROJECTZERO-PATCH(W85)
        // PROJECTZERO-PATCH(W5): a list opens, so it needs no message
        if (!isList(formData))
          setToast({
            type: "success",
            title: t("success"),
            message: t("project_created_successfully"),
          });

        if (setToFavorite) {
          handleAddToFavorites(res.id);
        }
        return handleNextStep(res.id);
      })
      .catch((err) => {
        try {
          // Handle the new error format where codes are nested in arrays under field names
          const errorData = err?.data ?? {};

          const nameError = errorData.name?.includes("PROJECT_NAME_ALREADY_EXIST");
          const identifierError = errorData?.identifier?.includes("PROJECT_IDENTIFIER_ALREADY_EXIST");
          const nameSpecialCharError = errorData?.name?.includes("PROJECT_NAME_CANNOT_CONTAIN_SPECIAL_CHARACTERS");

          if (nameError || identifierError || nameSpecialCharError) {
            if (nameError) {
              setToast({
                type: "error",
                title: t("toast.error"),
                message: t("project_name_already_taken"),
              });
            }

            if (identifierError) {
              setToast({
                type: "error",
                title: t("toast.error"),
                message: t("project_identifier_already_taken"),
              });
            }

            if (nameSpecialCharError) {
              setToast({
                type: "error",
                title: t("toast.error"),
                message: t("project_name_cannot_contain_special_characters"),
              });
            }
          } else {
            setToast({
              type: "error",
              title: t("toast.error"),
              message: t("something_went_wrong"),
            });
          }
        } catch (error) {
          // Fallback error handling if the error processing fails
          console.error("Error processing API error:", error);
          setToast({
            type: "error",
            title: t("toast.error"),
            message: t("something_went_wrong"),
          });
        }
      });
  };

  const handleClose = () => {
    onClose();
    setShouldAutoSyncIdentifier(true);
    setTimeout(() => {
      reset();
    }, 300);
  };

  return (
    <FormProvider {...methods}>
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="flex min-h-0 flex-1 flex-col p-3">
          {/* PROJECTZERO-PATCH(WT4) begin */}
          <div inert={frozen}>
            <ProjectCreateHeader handleClose={handleClose} isMobile={isMobile} />
          </div>
          <form
            id={formId}
            onSubmit={
              template.active
                ? (event) => {
                    event.preventDefault();
                    event.stopPropagation();
                    template.create();
                  }
                : handleSubmit(onSubmit)
            }
            className="flex min-h-0 flex-1 flex-col px-3"
            inert={frozen}
          >
            {/* PROJECTZERO-PATCH(WT4) end */}
            {/* the fields scroll under the cover so the action row stays pinned */}
            <div className="-mx-0.5 mt-8.5 min-h-0 flex-1 space-y-6 overflow-y-auto px-0.5 pt-0.5 pb-5">
              <ProjectCommonAttributes
                preview={template.active ? { ...template.projectErrors, kind: template.kind } : undefined} // PROJECTZERO-PATCH(WT4)
                setValue={setValue}
                isMobile={isMobile}
                shouldAutoSyncIdentifier={shouldAutoSyncIdentifier}
                setShouldAutoSyncIdentifier={setShouldAutoSyncIdentifier}
              />
              {/* PROJECTZERO-PATCH(WT4) begin */}
              {!template.active && <NewProjectPlace /* PROJECTZERO-PATCH(W5) */ />}
              <div className="flex flex-wrap items-center gap-2">
                {template.chip}
                <ProjectAttributes isMobile={isMobile} />
                {clients.chip /* PROJECTZERO-PATCH(W85) */}
              </div>
              {template.active && template.editor}
              {/* PROJECTZERO-PATCH(WT4) end */}
            </div>
          </form>
        </div>
        {/* PROJECTZERO-PATCH(WT4) */}
        {template.active ? template.actions : <ProjectCreateButtons handleClose={handleClose} formId={formId} />}
      </div>
    </FormProvider>
  );
});
