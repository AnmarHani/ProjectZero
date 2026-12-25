// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { useDropzone } from "react-dropzone";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { useFileSize } from "@/hooks/use-file-size";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { MOST_BYTES } from "./options";
import { importService } from "./service";

const TYPES = {
  "text/csv": [".csv"],
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
};

type Props = { projectId: string; busy: boolean; onChoose: (file: File) => void; onOpen: (id: string) => void };

/** The first step: a file, chosen or dropped, and the person's imports of the last day. */
export const FileStep = observer(function FileStep({ projectId, busy, onChoose, onOpen }: Props) {
  const { t } = useTranslation();
  const limit = Math.min(MOST_BYTES, useFileSize().maxFileSize);
  const [refused, setRefused] = useState("");
  const size = Math.floor(limit / 1024 / 1024);
  const { getRootProps, getInputProps, open, isDragActive } = useDropzone({
    accept: TYPES,
    maxSize: limit,
    multiple: false,
    noClick: true,
    noKeyboard: true,
    disabled: busy,
    onDropAccepted: ([file]) => {
      setRefused("");
      onChoose(file);
    },
    onDropRejected: ([{ errors }]) =>
      setRefused(
        t(
          errors.some(({ code }) => code === "file-too-large")
            ? "pz-imports:file.too_large"
            : "pz-imports:file.other_kind",
          { size }
        )
      ),
  });

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <div
          {...getRootProps({
            className: cn(
              "flex flex-col items-center gap-3 rounded-lg border border-dashed border-strong bg-layer-1 px-4 py-10 text-center",
              { "border-accent-strong bg-accent-subtle": isDragActive }
            ),
          })}
        >
          <input {...getInputProps()} aria-label={t("pz-imports:file.choose")} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-imports:file.choose")}
            loading={busy}
            disabled={busy}
            onClick={open}
          />
          <p className="max-w-md text-body-xs-regular text-secondary">{t("pz-imports:file.about", { size })}</p>
        </div>
        {refused && (
          <p role="alert" className="text-body-xs-regular text-danger-primary">
            {refused}
          </p>
        )}
      </div>
      <RecentImports projectId={projectId} onOpen={onOpen} />
    </div>
  );
});

const RecentImports = observer(function RecentImports({ projectId, onOpen }: Pick<Props, "projectId" | "onOpen">) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const { data, error, mutate } = useSWR(user && ["pz-imports", user.id, projectId], () =>
    importService.recent(projectId)
  );
  if (error && !data)
    return (
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-body-xs-regular text-secondary">{t("pz-imports:recent.not_loaded")}</p>
        <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={() => void mutate()} />
      </div>
    );
  if (!data?.results.length) return null;
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-body-sm-medium text-primary">{t("pz-imports:recent.title")}</h3>
      <ul className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle">
        {data.results.map(({ id, state, file_name, counts, created_at }) => (
          <li key={id} className="flex items-center gap-3 px-3 py-2">
            <div className="min-w-0 flex-1">
              <p className="truncate text-body-sm-regular text-primary">
                <bdi>{file_name}</bdi>
              </p>
              <p className="text-body-xs-regular text-tertiary">
                {t(`pz-imports:state.${state}`, { count: counts.done ?? 0 })}{" "}
                <time dateTime={created_at}>{dateAndTime(created_at)}</time>
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-imports:recent.open")}
              aria-label={t("pz-imports:recent.open_file", { file: file_name })}
              onClick={() => onOpen(id)}
            />
          </li>
        ))}
      </ul>
    </section>
  );
});
