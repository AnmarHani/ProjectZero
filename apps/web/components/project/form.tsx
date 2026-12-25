/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { InfoOutline } from "@makeplane/propel/icons"; // PROJECTZERO-PATCH(W37)
import { InputField } from "@makeplane/propel/components/input-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { EmojiPicker, Logo } from "@plane/blocks/emoji-icon-picker";
import { setToast } from "@plane/blocks/toast";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { EFileAssetType } from "@plane/types";
import type { IProject, IWorkspace } from "@plane/types";
import { renderFormattedDate } from "@plane/utils";
import { CoverImage } from "@/components/common/cover-image";
import { ImagePickerPopover } from "@/components/core/image-picker-popover";
import { TimezoneSelect } from "@/components/global";
// helpers
import { handleCoverImageChange } from "@/helpers/cover-image.helper";
// hooks
import { useProject } from "@/hooks/store/use-project";
import { usePlatformOS } from "@/hooks/use-platform-os";
// services
import { ProjectService } from "@/services/project";
import { ProjectZeroMadeFrom } from "@/projectzero/templates/made-from"; // PROJECTZERO-PATCH(WT5)

export interface IProjectDetailsForm {
  project: IProject;
  workspaceSlug: string;
  projectId: string;
  isAdmin: boolean;
}
const projectService = new ProjectService();

export function ProjectDetailsForm(props: IProjectDetailsForm) {
  const { project, workspaceSlug, projectId, isAdmin } = props;
  const { t } = useTranslation();
  // states
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  // store hooks
  const { updateProject } = useProject();
  const { isMobile } = usePlatformOS();

  // form info
  const {
    handleSubmit,
    watch,
    control,
    setValue,
    setError,
    reset,
    formState: { errors },
    getValues,
  } = useForm<IProject>({
    defaultValues: {
      ...project,
      workspace: (project.workspace as IWorkspace).id,
    },
  });
  // derived values
  // PROJECTZERO-PATCH(W37): network is always private, so currentNetwork is removed
  const coverImage = watch("cover_image_url");

  useEffect(() => {
    if (project && projectId !== getValues("id")) {
      reset({
        ...project,
        workspace: (project.workspace as IWorkspace).id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project, projectId]);

  // handlers
  const handleIdentifierChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const { value } = event.target;
    const alphanumericValue = value.replace(/[^a-zA-Z0-9]/g, "");
    const formattedValue = alphanumericValue.toUpperCase();
    setValue("identifier", formattedValue);
  };

  const handleUpdateChange = async (payload: Partial<IProject>) => {
    if (!workspaceSlug || !project) return;
    return (
      updateProject(workspaceSlug.toString(), project.id, payload)
        // oxlint-disable-next-line promise/always-return
        .then(() => {
          setToast({
            type: "success",
            title: t("toast.success"),
            message: t("project_settings.general.toast.success"),
          });
        })
        .catch((err) => {
          try {
            // Handle the new error format where codes are nested in arrays under field names
            const errorData = err ?? {};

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
        })
    );
  };

  const onSubmit = async (formData: IProject) => {
    if (!workspaceSlug) return;
    setIsLoading(true);
    const payload: Partial<IProject> = {
      name: formData.name,
      // PROJECTZERO-PATCH(W37): network is always private and enforced by the backend
      identifier: formData.identifier,
      description: formData.description,

      logo_props: formData.logo_props,
      timezone: formData.timezone,
    };

    // Handle cover image changes
    try {
      const coverImagePayload = await handleCoverImageChange(project.cover_image_url, formData.cover_image_url, {
        workspaceSlug: workspaceSlug.toString(),
        entityIdentifier: project.id,
        entityType: EFileAssetType.PROJECT_COVER,
        isUserAsset: false,
      });

      if (coverImagePayload) {
        Object.assign(payload, coverImagePayload);
      }
    } catch (error) {
      console.error("Error handling cover image:", error);
      setToast({
        type: "error",
        title: t("toast.error"),
        message: error instanceof Error ? error.message : "Failed to process cover image",
      });
      setIsLoading(false);
      return;
    }

    if (project.identifier !== formData.identifier)
      await projectService
        .checkProjectIdentifierAvailability(workspaceSlug, payload.identifier ?? "")
        // oxlint-disable-next-line promise/always-return
        .then(async (res) => {
          if (res.exists) setError("identifier", { message: t("common.identifier_already_exists") });
          else await handleUpdateChange(payload);
        });
    else await handleUpdateChange(payload);
    setTimeout(() => {
      setIsLoading(false);
    }, 300);
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)}>
      <div className="relative h-44 w-full">
        {/* PROJECTZERO-PATCH(W20) */}
        {/* PROJECTZERO-PATCH(W51) begin: a project without a cover had white text on a light placeholder */}
        <CoverImage
          src={coverImage}
          alt={t("project_cover_image_alt")}
          className="h-44 w-full rounded-md"
          showDefaultWhenEmpty
        />
        <div className="absolute inset-0 rounded-md bg-gradient-to-t from-black/80 via-black/50 to-transparent" />
        {/* PROJECTZERO-PATCH(W51) end */}
        <div className="absolute bottom-4 z-5 flex w-full items-end justify-between gap-3 px-4">
          <div className="flex flex-grow gap-3 truncate">
            <Controller
              control={control}
              name="logo_props"
              render={({ field: { value, onChange } }) => (
                <EmojiPicker
                  iconType="material"
                  closeOnSelect={false}
                  isOpen={isOpen}
                  handleToggle={(val: boolean) => setIsOpen(val)}
                  className="flex items-center justify-center"
                  buttonClassName="flex size-[52px] shrink-0 items-center justify-center rounded-lg bg-layer-3/50"
                  // PROJECTZERO-PATCH(W20)
                  label={
                    <>
                      <Logo logo={value} size={28} />
                      <span className="sr-only">{t("pz-places:edit_project_icon")}</span>
                    </>
                  }
                  // TODO: fix types
                  onChange={(val: any) => {
                    let logoValue = {};

                    if (val?.type === "emoji")
                      logoValue = {
                        value: val.value,
                      };
                    else if (val?.type === "icon") logoValue = val.value;

                    onChange({
                      in_use: val?.type,
                      [val?.type]: logoValue,
                    });
                    setIsOpen(false);
                  }}
                  defaultIconColor={value?.in_use && value.in_use === "icon" ? value?.icon?.color : undefined}
                  defaultOpen={value.in_use && value.in_use === "emoji" ? "emoji" : "icon"}
                  disabled={!isAdmin}
                />
              )}
            />
            <div className="flex flex-col gap-1 truncate text-on-color">
              <span className="truncate text-body-md-semibold">{watch("name")}</span>
              {/* PROJECTZERO-PATCH(W37): all projects are private, so the network indicator is removed */}
              <span className="text-body-xs-regular">{watch("identifier")}</span>
            </div>
          </div>
          <div className="flex flex-shrink-0 justify-center">
            <div>
              <Controller
                control={control}
                name="cover_image_url"
                render={({ field: { value, onChange } }) => (
                  <ImagePickerPopover
                    label={t("change_cover")}
                    control={control}
                    onChange={onChange}
                    value={value ?? null}
                    disabled={!isAdmin}
                    projectId={project.id}
                  />
                )}
              />
            </div>
          </div>
        </div>
      </div>
      <div className="mt-8 flex flex-col gap-8">
        <Controller
          control={control}
          name="name"
          rules={{
            required: t("name_is_required"),
            maxLength: {
              value: 255,
              message: t("pz-screens:project.name_too_long"), // PROJECTZERO-PATCH(W20)
            },
          }}
          render={({ field: { value, onChange, ref } }) => (
            <InputField
              size="lg"
              orientation="vertical"
              id="name"
              name="name"
              type="text"
              label={t("common.project_name")}
              ref={ref}
              value={value}
              onChange={onChange}
              error={errors?.name?.message}
              placeholder={t("common.project_name")}
              disabled={!isAdmin}
            />
          )}
        />
        <Controller
          name="description"
          control={control}
          render={({ field: { value, onChange } }) => (
            <TextAreaField
              size="lg"
              resize="none"
              autoResize
              maxRows={8}
              id="description"
              name="description"
              label={t("description")}
              value={value}
              placeholder={t("project_description_placeholder")}
              onChange={onChange}
              error={errors?.description?.message}
              disabled={!isAdmin}
            />
          )}
        />
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div>
            <Controller
              control={control}
              name="identifier"
              rules={{
                required: t("project_id_is_required"),
                validate: (value) => /^[ÇŞĞIİÖÜA-Z0-9]+$/.test(value.toUpperCase()) || t("project_id_allowed_char"),
                minLength: {
                  value: 1,
                  message: t("project_id_min_char"),
                },
                maxLength: {
                  value: 10,
                  message: t("project_id_max_char"),
                },
              }}
              render={({ field: { value, ref } }) => (
                <InputField
                  size="lg"
                  orientation="vertical"
                  id="identifier"
                  name="identifier"
                  type="text"
                  label={t("project_id")} // PROJECTZERO-PATCH(W20)
                  value={value}
                  onChange={handleIdentifierChange}
                  ref={ref}
                  error={errors?.identifier?.message}
                  placeholder={t("project_settings.general.enter_project_id")}
                  disabled={!isAdmin}
                  endIcon={
                    <Tooltip
                      label={t("project_id_tooltip_content")}
                      layout="stacked"
                      side="right"
                      align="start"
                      disabled={isMobile}
                    >
                      <span className="flex cursor-pointer items-center">
                        <InfoOutline className="size-4 text-placeholder" />
                      </span>
                    </Tooltip>
                  }
                />
              )}
            />
          </div>
          {/* PROJECTZERO-PATCH(W37): all projects are private, so the network field is removed */}
          <div className="flex flex-col gap-1.5">
            <Controller
              name="timezone"
              control={control}
              rules={{ required: t("project_settings.general.please_select_a_timezone") }}
              render={({ field: { value, onChange } }) => (
                <>
                  <TimezoneSelect
                    fieldLabel={t("common.project_timezone")}
                    errorMessage={errors.timezone?.message}
                    value={value}
                    // oxlint-disable-next-line no-shadow
                    onChange={(value: string) => {
                      onChange(value);
                    }}
                    label={t("common.project_timezone")}
                    error={Boolean(errors.timezone)}
                    buttonClassName="!border-subtle !shadow-none font-medium rounded-md"
                    disabled={!isAdmin}
                  />
                </>
              )}
            />
          </div>
        </div>
        <div className="flex items-center justify-between py-2">
          <>
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              label={isLoading ? t("updating") : t("common.update_project")}
              loading={isLoading}
              disabled={!isAdmin}
            />
            <span className="text-body-xs-regular text-placeholder italic">
              {t("common.created_on")} {renderFormattedDate(project?.created_at)}
            </span>
          </>
        </div>
        {/* PROJECTZERO-PATCH(WT5) */}
        <ProjectZeroMadeFrom kind="project" id={projectId} />
      </div>
    </form>
  );
}
