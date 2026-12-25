// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useDropzone } from "react-dropzone";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";

const TYPES = {
  "text/csv": [".csv"],
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
};
/** `core/sheets.py` takes no more. */
const MOST_MB = 10;

type Props = { busy: boolean; refused: string; onChoose: (file: File) => void };

/** A file with answers or with questions, chosen or dropped. */
export function FilePart({ busy, refused, onChoose }: Props) {
  const { t } = useTranslation();
  const [wrong, setWrong] = useState("");
  const { getRootProps, getInputProps, open, isDragActive } = useDropzone({
    accept: TYPES,
    maxSize: MOST_MB * 1024 * 1024,
    multiple: false,
    noClick: true,
    noKeyboard: true,
    disabled: busy,
    onDropAccepted: ([file]) => {
      setWrong("");
      onChoose(file);
    },
    onDropRejected: ([{ errors }]) => {
      const isTooLarge = errors.some(({ code }) => code === "file-too-large");
      setWrong(t(`pz-questionnaires:import.${isTooLarge ? "too_large" : "other_kind"}`, { size: MOST_MB }));
    },
  });
  const problem = wrong || refused;
  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h3 className="text-body-md-medium text-primary">{t("pz-questionnaires:import.file")}</h3>
        <p className="text-body-sm-regular text-secondary">{t("pz-questionnaires:import.file_about")}</p>
      </div>
      <div
        {...getRootProps({
          className: cn(
            "flex flex-wrap items-center justify-center gap-3 rounded-lg border border-dashed border-strong bg-layer-1 px-4 py-6",
            { "border-accent-strong bg-accent-subtle": isDragActive }
          ),
        })}
      >
        <input {...getInputProps()} aria-label={t("pz-questionnaires:import.choose_file")} />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-questionnaires:import.choose_file")}
          loading={busy}
          onClick={open}
        />
        <p className="text-body-xs-regular text-tertiary">{t("pz-questionnaires:import.drop", { size: MOST_MB })}</p>
      </div>
      {problem && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {problem}
        </p>
      )}
      <p className="text-body-xs-regular text-tertiary">{t("pz-questionnaires:import.microsoft")}</p>
    </section>
  );
}
