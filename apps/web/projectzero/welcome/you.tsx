// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { useDropzone } from "react-dropzone";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { ACCEPTED_AVATAR_IMAGE_MIME_TYPES_FOR_REACT_DROPZONE, MAX_FILE_SIZE } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { EFileAssetType } from "@plane/types";
import { cn, getFileURL } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { StepFrame } from "@/projectzero/setup/guide/step-frame";
import { FileService } from "@/services/file.service";
import { AppMap } from "./app-map";
import type { TWelcomeProps } from "./welcome";

const fileService = new FileService();

/** The name and photo that colleagues see beside a task or a comment. */
export const YouScreen = observer(function YouScreen({ nav }: TWelcomeProps) {
  const { t } = useTranslation();
  const { data: user, updateCurrentUser } = useUser();
  const [first, setFirst] = useState(user?.first_name ?? "");
  const [last, setLast] = useState(user?.last_name ?? "");
  const [needsName, setNeedsName] = useState(false);
  const [photoProblem, setPhotoProblem] = useState("");
  const [isSending, setIsSending] = useState(false);
  const photo = getFileURL(user?.avatar_url ?? "");

  const takePhoto = async (file: File) => {
    setIsSending(true);
    setPhotoProblem("");
    try {
      const asset = { entity_identifier: "", entity_type: EFileAssetType.USER_AVATAR };
      const { asset_url } = await fileService.uploadUserAsset(asset, file);
      await updateCurrentUser({ avatar_url: asset_url });
    } catch {
      setPhotoProblem(t("pz-welcome:you.photo_failed"));
    }
    setIsSending(false);
  };
  const { getRootProps, getInputProps, open, isDragActive } = useDropzone({
    accept: ACCEPTED_AVATAR_IMAGE_MIME_TYPES_FOR_REACT_DROPZONE,
    maxSize: MAX_FILE_SIZE,
    multiple: false,
    noClick: true,
    noKeyboard: true,
    onDropAccepted: ([file]) => void takePhoto(file),
    onDropRejected: () => setPhotoProblem(t("pz-welcome:you.photo_refused")),
  });

  const save = async () => {
    const [first_name, last_name] = [first.trim(), last.trim()];
    if (!first_name) {
      setNeedsName(true);
      return false;
    }
    if (first_name === user?.first_name && last_name === user?.last_name) return true;
    await updateCurrentUser({ first_name, last_name, display_name: `${first_name} ${last_name}`.trim() });
    return true;
  };

  return (
    <StepFrame
      nav={nav}
      title={t("pz-welcome:you.title")}
      about={t("pz-welcome:you.about")}
      onContinue={save}
      stage={
        <div className="flex flex-col gap-6">
          <Comment name={`${first} ${last}`.trim()} photo={photo} />
          <AppMap name={first} photo={photo} />
        </div>
      }
    >
      <div
        {...getRootProps({
          className: cn("flex items-center gap-4 rounded-lg border border-dashed border-strong p-4", {
            "border-accent-strong bg-accent-subtle": isDragActive,
          }),
        })}
      >
        <input {...getInputProps({ "aria-label": t("pz-welcome:you.photo") })} />
        <Face name={first} photo={photo} className="size-16 text-h4-semibold" />
        <div className="flex min-w-0 flex-col items-start gap-1.5">
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t(photo ? "pz-welcome:you.other_photo" : "pz-welcome:you.choose_photo")}
            loading={isSending}
            onClick={open}
          />
          <p
            role={photoProblem ? "alert" : undefined}
            className={cn("text-caption-md-regular text-tertiary", { "text-danger-primary": photoProblem })}
          >
            {photoProblem || t("pz-welcome:you.photo_about")}
          </p>
        </div>
      </div>
      <InputField
        size="xl"
        orientation="vertical"
        autoComplete="given-name"
        maxLength={50}
        label={t("pz-setup:first.names.first_name")}
        value={first}
        onChange={(event) => {
          setFirst(event.target.value);
          setNeedsName(false);
        }}
        error={needsName ? t("pz-setup:first.needed.first_name") : undefined}
      />
      <InputField
        size="xl"
        orientation="vertical"
        autoComplete="family-name"
        maxLength={50}
        label={t("pz-setup:first.names.last_name")}
        value={last}
        onChange={(event) => setLast(event.target.value)}
      />
    </StepFrame>
  );
});

function Face({ name, photo, className }: { name: string; photo?: string; className?: string }) {
  if (photo)
    return <img src={photo} alt="" className={cn("pz-arrive shrink-0 rounded-full object-cover", className)} />;
  return (
    <span
      aria-hidden="true"
      className={cn("grid shrink-0 place-items-center rounded-full bg-accent-primary text-on-color", className)}
    >
      {name.trim()[0]?.toUpperCase()}
    </span>
  );
}

/** How the person looks to others. */
function Comment({ name, photo }: { name: string; photo?: string }) {
  const { t } = useTranslation();
  return (
    <figure className="flex items-start gap-3 rounded-lg bg-surface-1 p-4 shadow-raised-200">
      <Face name={name} photo={photo} className="size-10 text-body-sm-semibold" />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <figcaption className="truncate text-body-sm-semibold text-primary">
          <bdi>{name || t("pz-setup:first.names.first_name")}</bdi>
        </figcaption>
        <span className="h-2 w-5/6 rounded-full bg-layer-3" />
        <span className="h-2 w-1/2 rounded-full bg-layer-3" />
      </div>
    </figure>
  );
}
