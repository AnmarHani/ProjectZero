// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
import { AddFiles } from "@/projectzero/fields/add-files";
import { FileRow } from "@/projectzero/fields/file-row";
import { NO_LIMITS } from "@/projectzero/fields/uploads";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestFileHref, requestFileService } from "@/projectzero/services/request-file.service";
import { useRefreshRequests, useRequestCommand } from "../detail/use-request";
import type { TRequestDetail, TRequestFile } from "../types";

/** The files on the request itself. Those of an answer and of a comment stand there. */
export function RequestFiles({ request: { id: requestId, pz } }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const headingId = useId();
  const command = useRequestCommand();
  const refresh = useRefreshRequests();
  const [sending, setSending] = useState<{ name: string; percent: number } | null>(null);
  const [problem, setProblem] = useState("");
  const { files = [], file_limits: limits = NO_LIMITS } = pz;
  const mayAdd = pz.actions.includes("add_file");
  if (files.length === 0 && !mayAdd) return null;

  const add = async (added: File[]) => {
    for (const file of added) {
      const { name } = file;
      setSending({ name, percent: 0 });
      try {
        // oxlint-disable-next-line no-await-in-loop
        await requestFileService.send(requestId, file, {}, (percent) => setSending({ name, percent }));
      } catch (refusal) {
        setProblem((refusal as TPzError).message || t("pz-request-files:not_sent", { name }));
        break;
      }
    }
    setSending(null);
    await refresh();
  };
  const remove = ({ id, name }: TRequestFile) =>
    command(async () => {
      await requestFileService.remove(requestId, id);
      setToast({ type: "success", title: t("pz-request-files:removed", { name }) });
    });

  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-3">
      <h2 id={headingId} className="text-body-sm-semibold text-primary">
        {t("pz-request-files:title")}
      </h2>
      {files.length > 0 && (
        <ul className="flex flex-col gap-1">
          {files.map((file) => (
            <FileRow
              key={file.id}
              file={file}
              href={requestFileHref(requestId, file.id)}
              onRemove={
                file.removable_until && new Date(file.removable_until) > new Date()
                  ? () => void remove(file)
                  : undefined
              }
            >
              <span className="truncate text-caption-md-regular text-tertiary max-sm:hidden">
                {file.by && t("pz-request-files:by", { name: isolated(file.by.display_name) })}{" "}
                {calculateTimeAgo(file.at)}
              </span>
            </FileRow>
          ))}
        </ul>
      )}
      {sending && (
        <p className="flex justify-between gap-3 text-body-xs-regular text-secondary">
          <span role="status">{t("pz-request-files:sending", { name: isolated(sending.name) })}</span>
          <span aria-hidden="true">{sending.percent}%</span>
        </p>
      )}
      {mayAdd && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <AddFiles
            limits={limits}
            room={limits.most - files.length}
            onAdd={(added) => void add(added)}
            onProblem={setProblem}
            loading={!!sending}
            disabled={!!sending}
          />
          <span className="text-caption-md-regular text-tertiary">{t("pz-request-files:who_reads")}</span>
        </div>
      )}
      {problem && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {problem}
        </p>
      )}
    </section>
  );
}
