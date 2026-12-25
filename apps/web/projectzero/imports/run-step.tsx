// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "react-router";
import Link from "next/link";
import useSWR, { mutate as reload } from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { LinearProgress } from "@makeplane/propel/components/linear-progress";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { useIssues } from "@/hooks/store/use-issues";
import { useLabel } from "@/hooks/store/use-label";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { isWorking } from "./options";
import { ProblemTable } from "./problem-table";
import { importService } from "./service";

const quietly = () => undefined;

/** The last step: how far the import is, what came of it, and the way back for a day. */
export const RunStep = observer(function RunStep({ projectId, id }: { projectId: string; id: string }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { data: user } = useUser();
  const { issues } = useIssues(EIssuesStoreType.PROJECT);
  const { fetchProjectStates } = useProjectState();
  const { fetchProjectLabels } = useLabel();
  const [asks, setAsks] = useState(false);
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState("");
  const { data, error, mutate } = useSWR(
    user && ["pz-import", user.id, projectId, id],
    () => importService.read(projectId, id),
    { refreshInterval: (latest) => (!latest || isWorking(latest.state) ? 2000 : 0) }
  );

  // The list behind the window shows what was made or taken back, with statuses and labels that are new.
  const working = data && isWorking(data.state);
  const was = useRef(working);
  useEffect(() => {
    if (was.current && working === false) {
      const slug = String(workspaceSlug);
      void issues.fetchIssuesWithExistingPagination(slug, projectId, "mutation").catch(quietly);
      void fetchProjectStates(slug, projectId).catch(quietly);
      void fetchProjectLabels(slug, projectId).catch(quietly);
      void reload(["pz-imports", user?.id, projectId]);
    }
    was.current = working;
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once at the end
  }, [working]);

  if (!data && error) return <CouldNotLoad title={t("pz-imports:run.not_loaded")} retry={mutate} />;
  if (!data)
    return (
      <Loader className="flex flex-col gap-2">
        <Loader.Item height="24px" width="60%" />
        <Loader.Item height="8px" width="100%" />
      </Loader>
    );

  const { state, counts, undo_until, kept, file_name } = data;
  const { total = 0, done = 0, failed = 0, left_out = 0, undone = 0 } = counts;

  const undo = async () => {
    setProblem("");
    setSending(true);
    try {
      await mutate(importService.undo(projectId, id), { revalidate: false });
    } catch (refusal) {
      setProblem((refusal as TPzError).message || t("pz-common:try_again"));
      void mutate();
    }
    setSending(false);
    setAsks(false);
  };

  return (
    <div className="flex flex-col gap-5">
      <p className="truncate text-body-xs-regular text-tertiary">
        <bdi>{file_name}</bdi>
      </p>
      {problem && <Banner variant="danger" placement="inline" title={problem} />}
      {working ? (
        <div className="flex flex-col gap-2">
          <p role="status" className="text-body-sm-medium text-primary">
            {state === "undoing" ? t("pz-imports:run.undoing") : t("pz-imports:run.running")}
          </p>
          {state !== "undoing" && (
            <>
              <LinearProgress
                aria-label={t("pz-imports:run.running")}
                size="md"
                variant="brand"
                showValue={false}
                value={total ? ((done + failed) / total) * 100 : 0}
              />
              <p className="text-body-xs-regular text-secondary">
                {t("pz-imports:run.progress", { done: done + failed, total })} {t("pz-imports:run.may_close")}
              </p>
            </>
          )}
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          <p role="status" className="text-body-sm-medium text-primary">
            {state === "undone"
              ? t("pz-imports:run.undone", { count: undone })
              : t("pz-imports:run.done", { count: done })}
            {state === "done" && failed + left_out > 0 && (
              <> {t("pz-imports:run.without", { count: failed + left_out })}</>
            )}
          </p>
          {undo_until && (
            <div className="flex flex-wrap items-center gap-3">
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-imports:undo.action")}
                onClick={() => setAsks(true)}
              />
              <p className="text-body-xs-regular text-tertiary">
                {t("pz-imports:undo.until", { time: dateAndTime(undo_until) })}
              </p>
            </div>
          )}
        </div>
      )}
      {kept.length > 0 && (
        <section className="flex flex-col gap-2">
          <h3 className="text-body-sm-medium text-primary">{t("pz-imports:run.kept", { count: counts.kept ?? 0 })}</h3>
          <ul className="flex max-h-60 flex-col gap-1 overflow-y-auto text-body-sm-regular">
            {kept.map((item) => (
              <li key={item.id} className="truncate">
                <Link
                  href={`/${workspaceSlug}/browse/${item.ref}/`}
                  className="text-link-primary [unicode-bidi:isolate] hover:underline"
                >
                  <bdi>{item.ref}</bdi> <bdi>{item.name}</bdi>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
      {state === "done" && <ProblemTable projectId={projectId} found={data} />}
      <ConfirmDialog
        isOpen={asks}
        isSubmitting={sending}
        variant="danger"
        handleClose={() => setAsks(false)}
        handleSubmit={undo}
        title={t("pz-imports:undo.title")}
        content={t("pz-imports:undo.about", { count: done })}
        primaryButtonText={{ default: t("pz-imports:undo.action"), loading: t("pz-imports:undo.action") }}
      />
    </div>
  );
});
