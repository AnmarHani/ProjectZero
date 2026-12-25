/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React, { forwardRef, useEffect } from "react";
import { observer } from "mobx-react";
import type { SubmitHandler } from "react-hook-form";
import { Controller, useForm } from "react-hook-form";
// plane imports
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { LabelsFilled } from "@makeplane/propel/icons";
import { getRandomLabelColor, LABEL_COLOR_OPTIONS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { Button } from "@makeplane/propel/components/button";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { ColorSwatchPicker } from "@plane/blocks/common";
import { setToast } from "@plane/blocks/toast";
import type { IIssueLabel } from "@plane/types";
import { useLabel } from "@/hooks/store/use-label"; // PROJECTZERO-PATCH(W20)
import { FillBar } from "@/projectzero/ai/fill-bar"; // PROJECTZERO-PATCH(WF1)
import { useFill } from "@/projectzero/ai/use-fill"; // PROJECTZERO-PATCH(WF1)

// error codes
const errorCodes = {
  LABEL_NAME_ALREADY_EXISTS: "LABEL_NAME_ALREADY_EXISTS",
};

export type TLabelOperationsCallbacks = {
  createLabel: (data: Partial<IIssueLabel>) => Promise<IIssueLabel>;
  updateLabel: (labelId: string, data: Partial<IIssueLabel>) => Promise<IIssueLabel>;
};

type TCreateUpdateLabelInlineProps = {
  labelForm: boolean;
  setLabelForm: React.Dispatch<React.SetStateAction<boolean>>;
  isUpdating: boolean;
  labelOperationsCallbacks: TLabelOperationsCallbacks;
  labelToUpdate?: IIssueLabel;
  onClose?: () => void;
};

const defaultValues: Partial<IIssueLabel> = {
  name: "",
  name_ar: "", // PROJECTZERO-PATCH(W20)
  color: "var(--text-color-secondary)",
};

export const CreateUpdateLabelInline = observer(
  forwardRef(function CreateUpdateLabelInline(
    props: TCreateUpdateLabelInlineProps,
    ref: React.ForwardedRef<HTMLDivElement>
  ) {
    const { labelForm, setLabelForm, isUpdating, labelOperationsCallbacks, labelToUpdate, onClose } = props;
    // form info
    const {
      handleSubmit,
      control,
      reset,
      formState: { errors, isSubmitting },
      watch,
      setValue,
      setFocus,
    } = useForm<IIssueLabel>({
      defaultValues,
    });

    const { t } = useTranslation();
    const { labelMap } = useLabel(); // PROJECTZERO-PATCH(W20)
    // PROJECTZERO-PATCH(WF1) begin: the Translate button fills in the empty one of the two names
    const fill = useFill(
      [{ key: "name", about: "label", en: watch("name") ?? "", ar: watch("name_ar") ?? "" }],
      (_key, side, text) => setValue(side === "en" ? "name" : "name_ar", text, { shouldDirty: true })
    );
    const proposed = (side: "en" | "ar") => (fill.isProposed("name", side) ? t("pz-ai:fill.proposed") : undefined);
    // PROJECTZERO-PATCH(WF1) end

    const handleClose = () => {
      fill.forget(); // PROJECTZERO-PATCH(WF1)
      setLabelForm(false);
      reset(defaultValues);
      if (onClose) onClose();
    };

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const getErrorMessage = (error: any, operation: "create" | "update"): string => {
      const errorData = error ?? {};

      // PROJECTZERO-PATCH(W20)
      const labelError = errorData.name?.includes(errorCodes.LABEL_NAME_ALREADY_EXISTS) || !!errorData.name_ar;
      if (labelError) {
        return t("label.create.already_exists");
      }

      // Fallback to general error messages
      if (operation === "create") {
        return errorData?.detail ?? errorData?.error ?? t("common.something_went_wrong");
      }

      return errorData?.error ?? t("project_settings.labels.toast.error");
    };

    const handleLabelCreate: SubmitHandler<IIssueLabel> = async (formData) => {
      if (isSubmitting) return;

      try {
        await labelOperationsCallbacks.createLabel(formData);
        handleClose();
        reset(defaultValues);
      } catch (error) {
        const errorMessage = getErrorMessage(error, "create");
        setToast({
          title: "Error!",
          type: "error",
          message: errorMessage,
        });
        reset(formData);
      }
    };

    const handleLabelUpdate: SubmitHandler<IIssueLabel> = async (formData) => {
      if (!labelToUpdate?.id || isSubmitting) return;

      try {
        await labelOperationsCallbacks.updateLabel(labelToUpdate.id, formData);
        reset(defaultValues);
        handleClose();
      } catch (error) {
        const errorMessage = getErrorMessage(error, "update");
        setToast({
          title: "Oops!",
          type: "error",
          message: errorMessage,
        });
        reset(formData);
      }
    };

    const handleFormSubmit = (formData: IIssueLabel) => {
      if (isUpdating) {
        handleLabelUpdate(formData);
      } else {
        handleLabelCreate(formData);
      }
    };

    /**
     * For settings focus on name input
     */
    useEffect(() => {
      setFocus("name");
    }, [setFocus, labelForm]);

    useEffect(() => {
      if (!labelToUpdate) return;

      // PROJECTZERO-PATCH(W20): the form changes the stored names, not the translated one
      setValue("name", labelMap[labelToUpdate.id]?.name ?? labelToUpdate.name);
      setValue("name_ar", labelMap[labelToUpdate.id]?.name_ar ?? "");
      setValue("color", labelToUpdate.color && labelToUpdate.color !== "" ? labelToUpdate.color : "#000");
    }, [labelMap, labelToUpdate, setValue]);

    useEffect(() => {
      if (labelToUpdate) {
        setValue("color", labelToUpdate.color && labelToUpdate.color !== "" ? labelToUpdate.color : "#000");
        return;
      }

      setValue("color", getRandomLabelColor());
    }, [labelToUpdate, setValue]);

    return (
      <>
        <div
          ref={ref}
          className={`flex w-full scroll-m-8 flex-wrap items-center gap-2 bg-transparent ${labelForm ? "" : "hidden"}`} // PROJECTZERO-PATCH(W20)
        >
          <div className="shrink-0">
            <Controller
              name="color"
              control={control}
              render={({ field: { value, onChange } }) => (
                <Popover>
                  <PopoverTrigger
                    render={
                      <IconButton
                        variant="secondary"
                        size="lg"
                        aria-label={t("aria_labels.color_picker.open")}
                        icon={<LabelsFilled width={16} height={16} color={watch("color")} />}
                      />
                    }
                  />
                  <PopoverContent variant="rich" side="bottom" align="start">
                    <div className="w-80 max-w-xs">
                      <ColorSwatchPicker colors={LABEL_COLOR_OPTIONS} value={value} onChange={onChange} />
                    </div>
                  </PopoverContent>
                </Popover>
              )}
            />
          </div>
          {/* PROJECTZERO-PATCH(W20) */}
          <div className="grid min-w-52 flex-1 grid-cols-1 gap-2 sm:grid-cols-2">
            <Controller
              control={control}
              name="name"
              rules={{
                // PROJECTZERO-PATCH(W20): one of the two is enough
                validate: (value, { name_ar }) => !!(value.trim() || name_ar?.trim()) || t("pz-common:name.needed"),
                maxLength: {
                  value: 255,
                  message: t("project_settings.labels.label_max_char"),
                },
              }}
              // oxlint-disable-next-line no-shadow
              render={({ field: { value, onChange, ref } }) => (
                <InputField
                  size="lg"
                  orientation="vertical"
                  id="labelName"
                  name="name"
                  type="text"
                  // oxlint-disable-next-line jsx_a11y/no-autofocus
                  autoFocus
                  value={value}
                  onChange={onChange}
                  ref={ref}
                  aria-label={t("pz-common:name.en")} // PROJECTZERO-PATCH(W20)
                  placeholder={t("pz-common:name.en")} // PROJECTZERO-PATCH(W20)
                  error={errors.name?.message}
                  hint={proposed("en")} // PROJECTZERO-PATCH(WF1)
                />
              )}
            />
            {/* PROJECTZERO-PATCH(W20) begin */}
            <Controller
              control={control}
              name="name_ar"
              rules={{ deps: ["name"] }}
              render={({ field: { value, onChange } }) => (
                <InputField
                  size="lg"
                  orientation="vertical"
                  id="labelNameAr"
                  name="name_ar"
                  type="text"
                  maxLength={255}
                  dir="rtl"
                  lang="ar"
                  value={value ?? ""}
                  onChange={onChange}
                  aria-label={t("pz-common:name.ar")}
                  placeholder={t("pz-common:name.ar")}
                  hint={proposed("ar")} // PROJECTZERO-PATCH(WF1)
                />
              )}
            />
            {/* PROJECTZERO-PATCH(W20) end */}
          </div>
          <Button variant="ghost" size="lg" stretch="auto" onClick={() => handleClose()} label={t("cancel")} />
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            onClick={(e) => {
              e.preventDefault();
              handleSubmit(handleFormSubmit)();
            }}
            loading={isSubmitting}
            label={isUpdating ? (isSubmitting ? t("updating") : t("update")) : isSubmitting ? t("adding") : t("add")}
          />
          {/* PROJECTZERO-PATCH(WF1) */}
          <div className="basis-full">
            <FillBar fill={fill} />
          </div>
        </div>
      </>
    );
  })
);
