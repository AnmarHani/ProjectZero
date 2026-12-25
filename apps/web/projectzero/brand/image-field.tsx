// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { useDropzone } from "react-dropzone";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { DeleteOutline } from "@makeplane/propel/icons";
import { ProjectZeroLogo } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { GROUNDS } from "./ground";
import type { TGround } from "./ground";

const TYPES = {
  "image/png": [".png"],
  "image/jpeg": [".jpg", ".jpeg"],
  "image/webp": [".webp"],
  "image/svg+xml": [".svg"],
};

type Props = {
  label: string;
  /** What the picture will stand on. */
  ground: TGround;
  url: string | null;
  onChoose: (file: File) => void;
  onRemove: () => void;
  error?: string;
  /** Whether it is the small picture without the name. */
  mark?: boolean;
};

/** One picture of the organization: shown, replaced, removed, or dropped onto the row. */
export function ImageField({ label, ground, url, onChoose, onRemove, error, mark }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const { getRootProps, getInputProps, open, isDragActive } = useDropzone({
    accept: TYPES,
    multiple: false,
    noClick: true,
    noKeyboard: true,
    onDropAccepted: ([file]) => onChoose(file),
  });

  return (
    <div role="group" aria-labelledby={id} className="flex flex-col gap-1">
      <div {...getRootProps({ className: "flex items-center gap-3" })}>
        <input {...getInputProps()} aria-labelledby={id} />
        <span
          style={GROUNDS[ground]}
          className={cn(
            "grid h-10 w-24 shrink-0 place-items-center overflow-hidden rounded-md border border-subtle bg-surface-1 p-1.5",
            { "border-dashed border-strong": !url, "border-accent-strong": isDragActive }
          )}
        >
          {url ? (
            <img src={url} alt="" className="max-h-full max-w-full object-contain" />
          ) : (
            <span aria-hidden="true" className="opacity-60">
              <ProjectZeroLogo ground={ground} height={16} mark={mark} />
            </span>
          )}
        </span>
        <span id={id} className="min-w-0 flex-1 text-body-xs-medium text-secondary">
          {label}
        </span>
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t(url ? "pz-branding:image.replace" : "pz-branding:image.upload")}
          aria-describedby={id}
          onClick={open}
        />
        {url && (
          <IconButton
            variant="ghost"
            size="sm"
            icon={<Icon icon={DeleteOutline} />}
            aria-label={t("pz-branding:image.remove", { image: label })}
            onClick={onRemove}
          />
        )}
      </div>
      {error && (
        <p role="alert" className="text-caption-md-regular text-danger-primary">
          {error}
        </p>
      )}
    </div>
  );
}
