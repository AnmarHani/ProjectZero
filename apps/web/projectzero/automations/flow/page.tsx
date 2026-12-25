// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { ReactFlowProvider } from "@xyflow/react";
import { observer } from "mobx-react";
import { useNavigate } from "react-router";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Drawer, DrawerPanel } from "@makeplane/propel/components/drawer";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { useUser } from "@/hooks/store/user";
import useSize from "@/hooks/use-window-size";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { Flow, RunRow } from "../model";
import { automation, type Trial } from "../service";
import { FlowBar, rowsToAsk } from "./bar";
import { Canvas } from "./canvas";
import { useCatalogue, useChoices } from "./choices";
import { ChoicesContext } from "./fields/choose";
import { EditorMenu } from "./editor-menu";
import { FlowList } from "./outline";
import { StepPanel } from "./panel";
import { RunBanner, RunsDrawer } from "./runs";
import { NamesContext } from "./say";
import { AddWindow, WhatStarts } from "./start";
import { StepList } from "./step-list";
import { FlowContext, FlowStore, isConflict, useFlowStore } from "./store";
import { StartWindow, TestWindow } from "./test-window";
import { readyTrial, tryOut } from "./trial";

type Props = { workspaceSlug: string; id: string };

/** One automation as a page of its own. */
export const FlowPage = observer(function FlowPage({ workspaceSlug, id }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { data, error, mutate } = useSWR(
    user ? ["pz-automation-flow", user.id, currentLocale, id] : null,
    () => automation.load(id),
    // The draft on the screen is the newer one. Whoever comes back to it later loads it again.
    {
      revalidateOnFocus: false,
      revalidateOnReconnect: false,
      revalidateIfStale: true,
      shouldRetryOnError: false,
      dedupingInterval: 0,
    }
  );
  const [opened, setOpened] = useState<Flow | null>(null);
  if (data && (opened?.id !== data.id || !opened)) setOpened(data);
  if (error && !opened) {
    const isMissing = (error as TPzError).code === "not_found";
    return isMissing ? <NotFound /> : <CouldNotLoad title={t("pz-flow:could_not_load")} retry={mutate} />;
  }
  if (!opened)
    return (
      <Loader className="flex size-full flex-col gap-4 p-4">
        <Loader.Item height="32px" width="40%" />
        <Loader.Item height="100%" />
      </Loader>
    );
  return <Editor key={opened.id} flow={opened} workspaceSlug={workspaceSlug} />;
});

const Editor = observer(function Editor({ flow, workspaceSlug }: { flow: Flow; workspaceSlug: string }) {
  const { t, currentLocale } = useTranslation();
  const [store] = useState(() => new FlowStore(flow, automation));
  const { choices, names } = useChoices(flow.place);
  const { catalogue, error, reload } = useCatalogue(flow.place);
  useEffect(() => {
    if (catalogue) store.setCatalogue(catalogue);
  }, [store, catalogue]);
  // Whoever closes the window right after a change is asked to wait a moment. Leaving the page saves.
  useEffect(() => {
    const hold = (event: BeforeUnloadEvent) => {
      if (store.saved === "unsaved" || store.saved === "saving" || store.saved === "failed") event.preventDefault();
    };
    window.addEventListener("beforeunload", hold);
    return () => {
      window.removeEventListener("beforeunload", hold);
      void store.save().catch(() => undefined);
    };
  }, [store]);
  return (
    <FlowContext.Provider value={store}>
      <NamesContext.Provider value={names}>
        <ChoicesContext.Provider value={choices}>
          <ReactFlowProvider>
            <PageHead title={store.name || t("pz-automation:title")} />
            {error && !catalogue ? (
              <CouldNotLoad title={t("pz-flow:could_not_load")} retry={reload} />
            ) : (
              <Layout key={currentLocale} workspaceSlug={workspaceSlug} isReady={!!catalogue} />
            )}
          </ReactFlowProvider>
        </ChoicesContext.Provider>
      </NamesContext.Provider>
    </FlowContext.Provider>
  );
});

type Asking = { until?: string } | "start" | null;

const Layout = observer(function Layout({ workspaceSlug, isReady }: { workspaceSlug: string; isReady: boolean }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const [width] = useSize();
  const isPhone = width < 768;
  const [hasRuns, setHasRuns] = useState(false);
  const [asking, setAsking] = useState<Asking>(null);
  /** What is tested: a step, or everything as `""`. */
  const [testing, setTesting] = useState<string | null>(null);
  const [failure, setFailure] = useState("");
  const [box, setBox] = useState<HTMLElement | null>(null);
  const { graph, flow, open } = store;
  useEffect(() => {
    if (isPhone) store.set({ asList: true });
  }, [isPhone, store]);
  useEffect(() => setFailure(""), [open]);

  /** A test of everything is shown on the canvas as it goes. One of a single step only fills in its result. */
  const begin = async (trial: Trial) => {
    const { until } = trial;
    setTesting(until ?? "");
    setFailure("");
    try {
      const run = await tryOut(store, trial, () => setAsking(null));
      if (!until) store.showRun(run);
      else {
        store.learn(run);
        if (store.open === until) store.set({ tab: "output" });
        const isReached = run.steps.some(({ node }) => node === until);
        if (!isReached) setFailure(run.error?.message || t("pz-flow:test.not_reached"));
      }
    } finally {
      setTesting(null);
    }
  };
  const test = (until?: string) => {
    const ready = readyTrial(store, until);
    if (!ready) return setAsking({ until });
    begin({ ...ready, until }).catch((problem: TPzError) => {
      if (isConflict(problem)) return;
      if (problem.code === "choose_an_item" || problem.code === "invalid_input" || problem.code === "not_found")
        setAsking({ until });
      else if (until) setFailure(problem.message || t("pz-common:try_again"));
      else setToast({ type: "error", title: problem.message || t("pz-common:try_again") });
    });
  };
  const watch = async ({ id }: RunRow) => {
    setHasRuns(true);
    store.showRun(await automation.run(id));
  };

  const panel = <StepPanel test={test} testing={testing} failure={failure} />;
  const isEmpty = isReady && !store.run && !graph.nodes.length && flow.can_edit;
  return (
    <div className="flex size-full min-h-0 flex-col">
      <FlowBar
        workspaceSlug={workspaceSlug}
        isPhone={isPhone}
        isTesting={testing === ""}
        hasRuns={hasRuns}
        showRuns={setHasRuns}
        test={() => test()}
        start={() => setAsking("start")}
      />
      <Banners workspaceSlug={workspaceSlug} />
      <div ref={setBox} className="relative flex min-h-0 flex-1">
        {width >= 1100 && !store.isLocked && !isEmpty && !store.asList && (
          <StepList
            isDraggable
            className="w-62 shrink-0 border-e border-subtle bg-surface-1"
            choose={(kind) => store.addAnywhere(kind)}
          />
        )}
        <div className="flex min-w-0 flex-1 flex-col">
          <RunBanner again={(run) => void watch(run)} />
          <EditorMenu test={testing === null ? test : undefined}>
            {isReady ? (
              store.asList ? (
                <FlowList />
              ) : (
                <Canvas />
              )
            ) : (
              <Loader className="flex size-full items-center justify-center gap-16">
                <Loader.Item height="72px" width="220px" />
                <Loader.Item height="72px" width="220px" />
              </Loader>
            )}
            {isEmpty && <WhatStarts />}
          </EditorMenu>
          {hasRuns && (
            <div className="h-60 shrink-0 border-t border-subtle max-md:h-1/2">
              <RunsDrawer isPhone={isPhone} close={() => setHasRuns(false)} />
            </div>
          )}
        </div>
        {open && !isPhone && <div className="w-96 shrink-0 border-s border-subtle max-lg:w-80">{panel}</div>}
        {isPhone && box && (
          <Drawer
            open={!!open}
            swipeDirection="right"
            onOpenChange={(isOpen, { reason, cancel }) => {
              if (reason === "focus-out" || reason === "outside-press") cancel();
              else if (!isOpen) store.openStep(null);
            }}
          >
            <DrawerPanel variant="inline" side="end" size="md" container={box} aria-label={t("pz-flow:tab.settings")}>
              {/* The settings bring their own edges, as beside the canvas. */}
              <div className="-mx-8 -my-7 min-h-0 flex-1">{panel}</div>
            </DrawerPanel>
          </Drawer>
        )}
      </div>
      <AddWindow />
      {asking === "start" ? (
        <StartWindow
          rows={rowsToAsk(store)}
          close={() => setAsking(null)}
          start={async (values) => {
            const trigger = store.graph.nodes.find(({ kind }) => kind === "manual")!.id;
            const run = await automation.start(flow.id, trigger, values);
            setAsking(null);
            await watch(run);
          }}
        />
      ) : (
        asking && <TestWindow until={asking.until} start={begin} close={() => setAsking(null)} />
      )}
    </div>
  );
});

function Banner({
  isAlert = false,
  children,
  actions,
}: {
  isAlert?: boolean;
  children: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div
      role={isAlert ? "alert" : "status"}
      className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-subtle bg-warning-subtle px-4 py-2 text-body-xs-regular text-primary"
    >
      <span className="min-w-0 flex-1 basis-64">{children}</span>
      {actions && <span className="flex gap-2">{actions}</span>}
    </div>
  );
}

/** What the person must know about this automation before they go on. */
const Banners = observer(function Banners({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const store = useFlowStore();
  const [busy, setBusy] = useState(false);
  const { flow, saved } = store;
  const act = async (action: () => Promise<void>) => {
    setBusy(true);
    try {
      await action();
    } catch (problem) {
      setToast({ type: "error", title: (problem as TPzError).message || t("pz-common:try_again") });
    } finally {
      setBusy(false);
    }
  };
  if (saved === "conflict")
    return (
      <Banner
        isAlert
        actions={
          <>
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-flow:conflict.copy")}
              disabled={busy}
              onClick={() =>
                void act(async () => {
                  const { description, graph } = store;
                  const name = t("pz-flow:copy_of", { name: store.name }).slice(0, 100);
                  const copy = await automation.create(flow.place, { name, description, graph });
                  void navigate(`/${workspaceSlug}/automations/${copy.id}/`);
                })
              }
            />
            <Button
              variant="primary"
              size="sm"
              stretch="auto"
              label={t("pz-flow:conflict.load")}
              disabled={busy}
              onClick={() => void act(async () => store.load(await automation.load(flow.id)))}
            />
          </>
        }
      >
        {t("pz-flow:conflict.text")}
      </Banner>
    );
  if (flow.state === "paused" && flow.stopped_because && flow.stopped_because !== "by_hand")
    return <Banner>{t(`pz-flow:paused.${flow.stopped_because}`)}</Banner>;
  if (flow.classic && flow.can_edit) return <Banner>{t("pz-flow:classic")}</Banner>;
  return null;
});
