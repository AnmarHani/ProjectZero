// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useRef, useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { EFileAssetType } from "@plane/types";
import { getAssetIdFromUrl } from "@plane/utils";
import { isStaticCoverImage, uploadCoverImage } from "@/helpers/cover-image.helper";
import { useProject } from "@/hooks/store/use-project";
import { useAppRouter } from "@/hooks/use-app-router";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { isWorking, templateService, type TRun, type TUse } from "@/projectzero/services/template.service";
import { useReloadAccess } from "@/projectzero/store/use-access";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { withCover } from "./project-row";

export type ProjectRunProps = {
  workspaceSlug: string;
  onClose: () => void;
  onUsed?: (run: TRun) => void;
  favorite?: (id: string) => void;
  onSubmitting: (value: boolean) => void;
};

export function useProjectRun({ workspaceSlug, onClose, onUsed, favorite, onSubmitting }: ProjectRunProps) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { templateRuns } = useProjectZero();
  const { fetchProjects } = useProject();
  const reload = useReloadAccess();
  const sending = useRef(false);
  const retries = useRef(new Map<string, { body: TUse; key: string }>());
  const [busy, setBusy] = useState(false);
  const [run, setRun] = useState<TRun | null>(null);
  const [failure, setFailure] = useState("");
  const [offline, setOffline] = useState(false);
  const observing = run && isWorking(run) ? run.id : null;
  useEffect(() => {
    if (!observing) return;
    return templateRuns.watch(observing, (next) => {
      setOffline(!next);
      if (next) setRun(next);
    });
  }, [templateRuns, observing]);

  const finished = useRef<string | null>(null);
  useEffect(() => {
    if (!run || isWorking(run) || finished.current === run.id) return;
    finished.current = run.id;
    const root = run.instances?.[0]?.root;
    if (!root || run.state !== "done") {
      setFailure(run.instances?.[0]?.error?.message ?? t("pz-templates:use.failed"));
      retries.current.clear();
      setRun(null);
      return;
    }
    const complete = async () => {
      await Promise.allSettled([fetchProjects(workspaceSlug), reload()]);
      favorite?.(root.id);
      onUsed?.(run);
      onClose();
      setToast({
        type: "success",
        title: t("pz-templates:use.created.project", { name: root.name }),
        actionItems: [
          {
            label: t("pz-templates:project_window.result"),
            onClick: () => router.push(`/${workspaceSlug}/templates/runs/${run.id}`),
            primary: true,
          },
        ],
      });
      router.push(`/${workspaceSlug}/projects/${root.id}/issues/`);
    };
    void complete();
  }, [run, workspaceSlug, fetchProjects, reload, favorite, onUsed, onClose, router, t]);

  const submit = async (id: string, body: TUse, cover?: string) => {
    if (sending.current || run) return;
    sending.current = true;
    setBusy(true);
    onSubmitting(true);
    setFailure("");
    setOffline(false);
    try {
      const signature = JSON.stringify([id, body, cover]);
      let request = retries.current.get(signature);
      if (!request) {
        let ready = body;
        if (cover && (isStaticCoverImage(cover) || cover.startsWith("/api/assets/"))) {
          const url = isStaticCoverImage(cover)
            ? await uploadCoverImage(cover, {
                workspaceSlug,
                entityType: EFileAssetType.PROJECT_COVER,
                entityIdentifier: "",
              })
            : cover;
          const asset = getAssetIdFromUrl(url);
          if (!asset) throw new Error();
          ready = withCover(body, asset);
        }
        request = { body: ready, key: crypto.randomUUID() };
        retries.current.set(signature, request);
      }
      setRun(await templateService.run(id, request.body, request.key));
    } catch (error) {
      const problem = error as TPzError | undefined;
      setFailure(problem?.code && problem.message ? problem.message : t("pz-common:try_again"));
    } finally {
      sending.current = false;
      setBusy(false);
      onSubmitting(false);
    }
  };
  return { submit, busy, run, offline, failure, clearFailure: () => setFailure("") };
}
