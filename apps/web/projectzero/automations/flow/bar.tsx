// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useNavigate } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { Switch } from "@makeplane/propel/components/switch";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  ArrowNarrowLeftOutline,
  CopyOutline,
  DeleteOutline,
  EditOutline,
  HierarchyOutline,
  HistoryOutline,
  BulletedListOutline,
  MoreHorizontalOutline,
  PlayOutline,
  RestoreOutline,
  WarningTriangleFilled,
} from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { StepIcon } from "../look";
import type { Problem } from "../model";
import { automation } from "../service";
import { stepOf } from "./graph";
import { useSpeaker } from "./say";
import { titleOf } from "./sentence";
import { isConflict, useFlowStore, type Saved } from "./store";
import { asked, triggersFor } from "./trial";
import { AboutWindow, VersionsWindow } from "./versions";

type Props = {
  workspaceSlug: string;
  isPhone: boolean;
  isTesting: boolean;
  hasRuns: boolean;
  showRuns: (show: boolean) => void;
  test: () => void;
  start: () => void;
};
type Open = "versions" | "about" | "delete" | "take_over" | null;

/** The name, how the draft is saved, and what one does with the whole automation. */
export const FlowBar = observer(function FlowBar(props: Props) {
  const { workspaceSlug, isPhone, isTesting, hasRuns, showRuns, test, start } = props;
  const { t } = useTranslation();
  const navigate = useNavigate();
  const store = useFlowStore();
  const { data: user } = useUser();
  const [open, setOpen] = useState<Open>(null);
  const [showsProblems, setShowsProblems] = useState(false);
  const [busy, setBusy] = useState<"publish" | "switch" | "delete" | null>(null);
  const { flow, saved, graph, kinds } = store;
  const back = `/${workspaceSlug}/automations/`;
  const isOn = flow.state === "on";
  const isStuck = saved === "conflict";

  const run = async (what: NonNullable<typeof busy>, act: () => Promise<void>) => {
    if (busy) return;
    setBusy(what);
    try {
      await act();
    } catch (error) {
      const { code, message, details } = error as TPzError;
      if (code === "has_problems") {
        store.refused((details as { problems?: Problem[] } | undefined)?.problems ?? flow.problems);
        setShowsProblems(true);
      } else if (!isConflict(error)) setToast({ type: "error", title: message || t("pz-common:try_again") });
    } finally {
      setBusy(null);
    }
  };
  const publish = (state: "on" | "off") =>
    run("publish", async () => {
      await store.publish(state);
      store.set({ isStrict: false });
      setToast({
        type: "success",
        title: t(state === "on" ? "pz-flow:publish.done" : "pz-flow:publish.done_off"),
      });
    });
  // One that was switched off on purpose stays off until somebody switches it on.
  const next = flow.published && !isOn ? "off" : "on";
  const askToPublish = () => {
    if (flow.published && flow.author.id !== user?.id) setOpen("take_over");
    else void publish(next);
  };
  const toggle = (on: boolean) => {
    if (on && !flow.published && !flow.classic) void publish("on");
    else void run("switch", () => store.setState(on ? "on" : "off"));
  };
  const duplicate = async () => {
    try {
      const copy = await automation.create(flow.place, {
        name: t("pz-flow:copy_of", { name: store.name }).slice(0, 100),
        description: store.description,
        graph,
      });
      void navigate(`${back}${copy.id}/`);
    } catch (error) {
      setToast({ type: "error", title: (error as TPzError).message || t("pz-common:try_again") });
    }
  };
  const byHand = triggersFor(store).find(({ kind }) => kind === "manual");
  const canStart = isOn && !!byHand && !flow.classic;

  const more = (
    <Menu>
      <MenuTrigger
        render={
          <IconButton
            variant="ghost"
            size="md"
            aria-label={t("pz-flow:more")}
            icon={<Icon icon={MoreHorizontalOutline} />}
          />
        }
      />
      <MenuContent align="end">
        {canStart && <MenuItem label={t("pz-flow:start.title")} icon={<Icon icon={PlayOutline} />} onClick={start} />}
        <MenuItem
          label={t(store.asList ? "pz-flow:view.canvas" : "pz-flow:view.list")}
          icon={<Icon icon={store.asList ? HierarchyOutline : BulletedListOutline} />}
          onClick={() => store.set({ asList: !store.asList })}
        />
        <MenuItem
          label={t("pz-flow:runs.title")}
          icon={<Icon icon={HistoryOutline} />}
          onClick={() => showRuns(!hasRuns)}
        />
        <MenuItem
          label={t("pz-flow:versions.title")}
          icon={<Icon icon={RestoreOutline} />}
          onClick={() => setOpen("versions")}
        />
        {flow.can_edit && (
          <>
            <MenuItem
              label={t("pz-flow:about_it.title")}
              icon={<Icon icon={EditOutline} />}
              onClick={() => setOpen("about")}
            />
            <MenuItem
              label={t("pz-flow:duplicate")}
              icon={<Icon icon={CopyOutline} />}
              onClick={() => void duplicate()}
            />
            <MenuItem
              label={t("pz-flow:remove.title")}
              icon={<Icon icon={DeleteOutline} />}
              variant="danger"
              onClick={() => setOpen("delete")}
            />
          </>
        )}
      </MenuContent>
    </Menu>
  );

  return (
    <header className="flex flex-wrap items-center gap-x-2 gap-y-2 border-b border-subtle bg-surface-1 px-3 py-2">
      <Tooltip label={t("pz-flow:back")}>
        <IconButton
          variant="ghost"
          size="md"
          aria-label={t("pz-flow:back")}
          nativeButton={false}
          icon={<ArrowNarrowLeftOutline className="size-4 rtl:rotate-180" />}
          render={<Link href={back} />}
        />
      </Tooltip>
      <div className="flex min-w-0 flex-1 items-center gap-x-2 max-md:flex-col max-md:items-stretch">
        <Name />
        <SavedState saved={saved} />
      </div>
      {isPhone && more}
      <div className="flex items-center gap-2 max-md:w-full">
        {!isPhone && (
          <>
            <Tooltip label={t(store.asList ? "pz-flow:view.canvas" : "pz-flow:view.list")}>
              <IconButton
                variant="ghost"
                size="md"
                aria-label={t(store.asList ? "pz-flow:view.canvas" : "pz-flow:view.list")}
                icon={<Icon icon={store.asList ? HierarchyOutline : BulletedListOutline} />}
                onClick={() => store.set({ asList: !store.asList })}
              />
            </Tooltip>
            <Tooltip label={t("pz-flow:runs.title")}>
              <IconButton
                variant="ghost"
                size="md"
                aria-label={t("pz-flow:runs.title")}
                aria-pressed={hasRuns}
                icon={<Icon icon={HistoryOutline} />}
                onClick={() => showRuns(!hasRuns)}
              />
            </Tooltip>
          </>
        )}
        {flow.can_edit && (
          <>
            {flow.problems.length > 0 && !store.run && <Problems isOpen={showsProblems} setIsOpen={setShowsProblems} />}
            <span className="max-md:ms-auto">
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-flow:test.do")}
                loading={isTesting}
                disabled={!graph.nodes.length || isStuck || !!store.run}
                onClick={test}
              />
            </span>
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-flow:publish.do")}
              loading={busy === "publish"}
              disabled={!store.isPublishable || !graph.nodes.length || isStuck || !!store.run || !kinds.size}
              onClick={askToPublish}
            />
          </>
        )}
        <Tooltip label={t(isOn ? "pz-flow:state.on_about" : "pz-flow:state.off_about")}>
          <span className="flex items-center gap-1.5 ps-1">
            <Switch
              size="md"
              aria-label={t("pz-flow:state.switch")}
              checked={isOn}
              disabled={!flow.can_edit || !!busy || isStuck || (!graph.nodes.length && !isOn)}
              onCheckedChange={toggle}
            />
            <span aria-hidden="true" className="min-w-7 text-body-xs-medium text-secondary">
              {t(isOn ? "pz-flow:state.on" : "pz-flow:state.off")}
            </span>
          </span>
        </Tooltip>
        {!isPhone && more}
      </div>
      {open === "versions" && <VersionsWindow close={() => setOpen(null)} />}
      {open === "about" && <AboutWindow close={() => setOpen(null)} />}
      <ConfirmDialog
        isOpen={open === "take_over"}
        variant="primary"
        title={t("pz-flow:take_over.title")}
        content={t("pz-flow:take_over.text", { name: flow.author.display_name })}
        primaryButtonText={{ default: t("pz-flow:publish.do"), loading: t("pz-flow:publish.do") }}
        isSubmitting={busy === "publish"}
        handleClose={() => setOpen(null)}
        handleSubmit={() => publish(next).then(() => setOpen(null))}
      />
      <ConfirmDialog
        isOpen={open === "delete"}
        title={t("pz-flow:remove.title")}
        content={t("pz-flow:remove.text")}
        primaryButtonText={{ default: t("common.delete"), loading: t("common.delete") }}
        isSubmitting={busy === "delete"}
        handleClose={() => setOpen(null)}
        handleSubmit={() =>
          run("delete", async () => {
            await automation.remove(flow.id);
            store.leave();
            setToast({ type: "success", title: t("pz-flow:remove.done") });
            void navigate(back);
          })
        }
      />
    </header>
  );
});

/** The name, which a click makes a field. An empty one comes back as it was. */
const Name = observer(function Name() {
  const { t } = useTranslation();
  const store = useFlowStore();
  return (
    <h1 className="min-w-0 max-md:flex-1">
      <input
        dir="auto"
        aria-label={t("pz-flow:name")}
        className="[field-sizing:content] h-8 max-w-md min-w-32 truncate rounded-md border border-transparent bg-transparent px-1.5 text-body-md-medium text-primary hover:border-subtle focus-visible:border-strong focus-visible:outline-2 focus-visible:outline-accent-strong disabled:hover:border-transparent max-md:w-full max-md:max-w-full"
        maxLength={100}
        value={store.name}
        disabled={!store.flow.can_edit}
        onChange={(event) => store.setText({ name: event.target.value })}
        onBlur={() => !store.name.trim() && store.setText({ name: store.flow.name })}
        onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
      />
    </h1>
  );
});

const SavedState = observer(function SavedState({ saved }: { saved: Saved }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const { flow } = store;
  if (!flow.can_edit) return <Quiet>{t("pz-flow:saved.reading")}</Quiet>;
  // One of the earlier form that nobody has touched here is no draft yet.
  if (saved === "conflict" || (saved === "saved" && flow.classic && !flow.changed)) return null;
  if (saved === "failed")
    return (
      <span role="alert" className="flex items-center gap-2 text-caption-md-regular text-danger-primary">
        {store.failure || t("pz-flow:saved.failed")}
        <button
          type="button"
          className="font-medium underline"
          onClick={() => void store.save().catch(() => undefined)}
        >
          {t("common.retry")}
        </button>
      </span>
    );
  if (saved !== "saved") return <Quiet>{t("pz-flow:saved.saving")}</Quiet>;
  return (
    <Quiet>
      {t(!flow.published ? "pz-flow:saved.draft" : flow.changed ? "pz-flow:saved.changed" : "pz-flow:saved.live")}
    </Quiet>
  );
});
const Quiet = ({ children }: { children: ReactNode }) => (
  <span role="status" className="shrink-0 text-caption-md-regular text-tertiary max-md:px-1.5">
    {children}
  </span>
);

/** What still stands in the way of publishing. Each row leads to its step and setting. */
const Problems = observer(function Problems({
  isOpen,
  setIsOpen,
}: {
  isOpen: boolean;
  setIsOpen: (o: boolean) => void;
}) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const { flow, graph, kinds } = store;
  return (
    <Popover open={isOpen} onOpenChange={setIsOpen}>
      <PopoverTrigger
        aria-label={t("pz-flow:problems.count", { n: flow.problems.length })}
        render={
          <button
            type="button"
            className="flex h-7 items-center gap-1.5 rounded-md px-2 text-body-xs-medium text-secondary hover:bg-layer-transparent-hover focus-visible:outline-2 focus-visible:outline-accent-strong max-md:h-11"
          />
        }
      >
        <WarningTriangleFilled aria-hidden="true" className="size-4 text-warning-primary" />
        {flow.problems.length}
      </PopoverTrigger>
      <PopoverContent side="bottom" align="end" aria-label={t("pz-flow:problems.title")}>
        <div className="-m-1 flex max-h-96 w-80 max-w-[calc(100vw-2rem)] flex-col overflow-y-auto p-2">
          <p className="px-2 pt-1 pb-2 text-body-xs-medium text-primary">{t("pz-flow:problems.title")}</p>
          <ul>
            {flow.problems.map(({ node, field, code, message }) => {
              const step = stepOf(graph, node);
              const key = field?.split(".")[0];
              const about = step && kinds.get(step.kind)?.fields.find((each) => each.key === key)?.label;
              return (
                <li key={`${node}.${field}.${code}`}>
                  <button
                    type="button"
                    disabled={!step}
                    className="flex w-full items-start gap-2.5 rounded-md px-2 py-1.5 text-start focus-visible:outline-2 focus-visible:outline-accent-strong enabled:hover:bg-layer-transparent-hover"
                    onClick={() => {
                      setIsOpen(false);
                      store.set({ isStrict: true });
                      store.openStep(step!.id, "settings", key ?? null);
                    }}
                  >
                    {step && <StepIcon kind={kinds.get(step.kind)} size="sm" />}
                    <span className="flex min-w-0 flex-col">
                      <span className="text-body-xs-regular wrap-anywhere text-primary">
                        {about && <bdi>{about}: </bdi>}
                        {message}
                      </span>
                      {step && (
                        <bdi className="truncate text-caption-md-regular text-tertiary">{titleOf(step, speaker)}</bdi>
                      )}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      </PopoverContent>
    </Popover>
  );
});

export const rowsToAsk = (store: ReturnType<typeof useFlowStore>) => {
  const step = triggersFor(store).find(({ kind }) => kind === "manual");
  return step ? asked(step, store.kinds.get(step.kind)) : [];
};
