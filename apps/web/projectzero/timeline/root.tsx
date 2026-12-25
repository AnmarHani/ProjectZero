// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useContext, useEffect, useState, type ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import type { IBlockUpdateData, TIssue } from "@plane/types";
import { useTranslation } from "@plane/i18n";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useUser } from "@/hooks/store/user";
import { useTimeLineChartStore } from "@/hooks/use-timeline-chart";
import { StoreContext } from "@/lib/store-context";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { Chart } from "./chart";
import { ScheduleDialog } from "./dialogs";
import { dates, visibleNetwork, type Edge } from "./model";
import { timeline, type Impact, type Move } from "./service";

export type Layout = {
  ids: string[];
  title: string;
  bulk: boolean;
  readOnly: boolean;
  isEpic: boolean;
  quickAdd?: ReactNode;
  next?: () => void;
  reorder?: (issue: TIssue, data: IBlockUpdateData) => void;
};

export const TaskTimeline = observer(function TaskTimeline(props: Layout) {
  const { data: user } = useUser();
  return user ? <Schedule key={user.id} user={user.id} {...props} /> : null;
});

const Schedule = observer(function Schedule({ user, ids, ...layout }: Layout & { user: string }) {
  const { t } = useTranslation();
  const store = useContext(StoreContext)?.issue.issues;
  const { setBlockIds } = useTimeLineChartStore();
  const [selected, select] = useState("");
  const [proposal, propose] = useState<{ move: Move; impact: Impact }>();
  const [busy, setBusy] = useState(false);
  const [failure, fail] = useState("");
  const requested = ids.filter((id) => !store?.getIssueById(id)?.tempId);
  const { data, error, mutate } = useSWR(["pz-timeline", user, requested], () => timeline.read(requested), {
    keepPreviousData: true,
    shouldRetryOnError: false,
  });
  useEffect(() => {
    setBlockIds(ids);
    return () => setBlockIds([]);
  }, [ids, setBlockIds]);
  const { visible, writable, edges, milestones } = visibleNetwork(data ?? [], layout.readOnly);
  const rows = ids.flatMap((id) => {
    const item = visible.has(id) && store?.getIssueById(id);
    return item ? [item] : [];
  });
  const task = rows.find((item) => item.id === selected);
  const close = () => {
    select("");
    propose(undefined);
    fail("");
  };
  const send = async (operation: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    fail("");
    try {
      await operation();
    } catch (e) {
      const problem = e as TPzError;
      const message = problem.message || t("pz-timeline:failed");
      if (selected) fail(message);
      else setToast({ type: "error", title: t("pz-timeline:failed"), message });
      void mutate();
    } finally {
      setBusy(false);
    }
  };
  const commit = async (move: Move, cascade?: string) => {
    const result = await timeline.move("move", move, cascade);
    for (const change of result.changes) {
      if (store?.getIssueById(change.id)) store.updateIssue(change.id, dates(change));
    }
    close();
    setToast({ type: "success", title: t("pz-timeline:saved") });
  };
  const move = (request: Move) =>
    void send(async () => {
      const impact = await timeline.move("preview", request);
      if (impact.changes.length > 1) {
        select(request.id);
        propose({ move: request, impact });
      } else await commit(request);
    });
  const link = (edge: Edge, remove = false) =>
    void send(async () => {
      await timeline.link(remove ? "unlink" : "link", edge);
      close();
      void mutate();
      setToast({ type: "success", title: t(remove ? "pz-timeline:removed" : "pz-timeline:linked") });
    });
  if (error)
    return (
      <div role="alert" className="flex items-center gap-3 p-5 text-body-sm-regular">
        {t("pz-timeline:load_failed")}{" "}
        <button type="button" className="text-link-primary" onClick={() => void mutate()}>
          {t("common.retry")}
        </button>
      </div>
    );
  if (!data)
    return (
      <Loader className="flex flex-col gap-3 p-5">
        {[0, 1, 2].map((i) => (
          <Loader.Item key={i} height="38px" />
        ))}
      </Loader>
    );
  return (
    <>
      <Chart
        {...layout}
        rows={rows}
        milestones={milestones}
        writable={writable}
        edges={edges}
        busy={busy}
        edit={select}
        move={move}
        link={link}
      />
      {task && (
        <ScheduleDialog
          key={task.id}
          task={task}
          rows={rows}
          writable={writable}
          edges={edges}
          busy={busy}
          error={failure}
          close={close}
          move={move}
          link={link}
          impact={proposal?.impact}
          commit={(cascade) => proposal && void send(() => commit(proposal.move, cascade))}
        />
      )}
    </>
  );
});
