// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { DragEvent, KeyboardEvent } from "react";
import {
  applyNodeChanges,
  Background,
  MiniMap,
  ReactFlow,
  useReactFlow,
  useStore,
  type Connection,
  type EdgeTypes,
  type NodeChange,
  type NodeTypes,
} from "@xyflow/react";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import { Icon, type IconGlyph } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  AddOutline,
  FullScreenOutline,
  HierarchyOutline,
  MinusOutline,
  OverviewOutline,
  RedoOutline,
  UndoOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { Line, Step } from "../model";
import { useWords } from "../use-words";
import { CARD_WIDTH, StepCard, type StepNode } from "./card";
import {
  connect,
  disconnect,
  ERROR,
  inOrder,
  isSameLine,
  lineKey,
  linesFrom,
  linesTo,
  mainPort,
  mayConnect,
  spotAfter,
  STEP_X,
  stepOf,
} from "./graph";
import { NAME, useEditing } from "./actions";
import { LineBetween, type LineEdge } from "./line";
import { useSpeaker } from "./say";
import { DRAGGED } from "./step-list";
import { useFlowStore } from "./store";
import { useStepLabels } from "./use-step-labels";
import { calm, FIT, lineAt, useView } from "./view";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "@xyflow/react/dist/base.css";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "./canvas.css";

const nodeTypes: NodeTypes = { step: StepCard };
const edgeTypes: EdgeTypes = { line: LineBetween };
const GRID: [number, number] = [20, 20];
const MANY = 12;

const lineOf = ({ source, sourceHandle, target }: Connection): Line => ({
  from: source,
  port: sourceHandle ?? "next",
  to: target,
});

/** The drawing of an automation, always from left to right. */
export const Canvas = observer(function Canvas() {
  const { t } = useWords();
  const store = useFlowStore();
  const { kinds } = store;
  const speaker = useSpeaker();
  const labels = useStepLabels();
  const flow = useReactFlow<StepNode, LineEdge>();
  const { fit, tidyUp } = useView();
  const editing = useEditing();
  const box = useRef<HTMLDivElement>(null);
  const [nodes, setNodes] = useState<StepNode[]>([]);
  const [near, setNear] = useState<string | null>(null);
  const [hasMap, setHasMap] = useState<boolean | null>(null);
  const graph = store.shown;
  const { selected, line } = store;

  // The nodes keep what React Flow measured of them. Everything else comes from the store.
  useEffect(() => {
    setNodes((now) => {
      const known = new Map(now.map((node) => [node.id, node]));
      // Tab goes through the steps in the order in which they run.
      return inOrder(graph, kinds).map(({ id, x, y }) =>
        Object.assign({}, known.get(id), {
          id,
          type: "step" as const,
          data: {},
          position: { x, y },
          selected: selected.includes(id),
          ariaLabel: labels.get(id),
          ariaRole: "group" as const,
          domAttributes: { "aria-roledescription": t("pz-flow:step.role") } as StepNode["domAttributes"],
        })
      );
    });
  }, [graph, kinds, selected, labels, t]);

  const edges = useMemo(
    () =>
      graph.edges.map((each): LineEdge => {
        const { from, port, to } = each;
        const isSelected = !!line && isSameLine(line, each);
        const isNear = near === lineKey(each);
        return {
          id: lineKey(each),
          type: "line",
          source: from,
          sourceHandle: port,
          target: to,
          selected: isSelected,
          focusable: false,
          data: { line: each, isNear },
        };
      }),
    [graph.edges, line, near]
  );

  const onNodesChange = (changes: NodeChange<StepNode>[]) => {
    const next = applyNodeChanges(changes, nodes);
    setNodes(next);
    if (changes.some(({ type }) => type === "select"))
      store.select(next.filter((node) => node.selected).map(({ id }) => id));
  };
  const keepPlaces = () => {
    const places = new Map(flow.getNodes().map(({ id, position }) => [id, position]));
    const isMoved = store.graph.nodes.some(({ id, x, y }) => places.get(id)?.x !== x || places.get(id)?.y !== y);
    if (!isMoved) return;
    store.change({
      ...store.graph,
      nodes: store.graph.nodes.map((step) => ({ ...step, ...places.get(step.id) })),
    });
  };

  const isValid = useCallback(
    (connection: Connection | LineEdge) => mayConnect(store.graph, store.kinds, lineOf(connection as Connection)),
    [store]
  );

  const reveal = useCallback(
    (id: string) => {
      const step = stepOf(store.shown, id);
      const frame = box.current?.getBoundingClientRect();
      if (!step || !frame) return;
      const { x: left, y: top, zoom } = flow.getViewport();
      const [x, y] = [step.x * zoom + left, step.y * zoom + top];
      // With room for the `+` behind it.
      const isInside =
        x >= 0 && y >= 0 && x + (CARD_WIDTH + 48) * zoom <= frame.width && y + 100 * zoom <= frame.height - 48;
      if (!isInside) void flow.setCenter(step.x + CARD_WIDTH / 2, step.y + 50, { zoom, duration: calm() });
    },
    [flow, store]
  );
  // The panel takes room from the canvas, so the chosen step is looked for after it is there.
  const { open } = store;
  useEffect(() => {
    if (!open) return;
    const frame = requestAnimationFrame(() => reveal(open));
    return () => cancelAnimationFrame(frame);
  }, [open, reveal]);

  // The banner and the list of runs take room as well, and a run may have other steps than the draft.
  const shownRun = store.run?.id;
  useEffect(() => {
    if (!shownRun) return;
    const frame = requestAnimationFrame(() => void flow.fitView({ ...FIT, duration: calm() }));
    return () => cancelAnimationFrame(frame);
  }, [shownRun, flow]);

  const focus = (id: string | undefined) => {
    if (!id) return;
    store.select([id]);
    box.current?.querySelector<HTMLElement>(`.react-flow__node[data-id="${id}"]`)?.focus({ preventScroll: true });
    reveal(id);
  };
  /** After a click beside the steps, Delete and the other keys are still meant for the canvas. */
  const takeKeys = () => box.current?.focus({ preventScroll: true });

  /** From one step to another as they stand beside each other: along the lines, or up and down. */
  const neighbour = (step: Step, key: string): string | undefined => {
    if (key === "ArrowRight") return linesFrom(graph, step.id)[0]?.to;
    if (key === "ArrowLeft") return linesTo(graph, step.id)[0]?.from;
    const direction = key === "ArrowDown" ? 1 : -1;
    const others = graph.nodes.filter(({ y }) => (y - step.y) * direction > 0);
    return sortBy(others, ({ x, y }) => Math.abs(x - step.x) * 2 + Math.abs(y - step.y))[0]?.id;
  };

  const onKeyDown = (event: KeyboardEvent) => {
    const target = event.target as HTMLElement;
    if (target.closest("input, textarea, [contenteditable=true]")) return;
    const { key } = event;
    const step = stepOf(graph, target.closest<HTMLElement>(".react-flow__node")?.dataset.id);
    const withControl = event.ctrlKey || event.metaKey;
    const chosen = store.selected.length ? store.selected : step ? [step.id] : [];
    const act = (): boolean => {
      if (withControl) {
        if (key === "z" || key === "Z") store.step(event.shiftKey);
        else if (key === "y") store.step(true);
        else if (key === "a") store.select(graph.nodes.map(({ id }) => id));
        else if (key === "c") return editing.copy(chosen);
        else if (key === "x") editing.cut(chosen);
        else if (key === "v") store.paste();
        else if (key === "d") store.duplicate(chosen);
        else return false;
        return true;
      }
      if (key === "Delete" || key === "Backspace") {
        if (store.line) store.change(disconnect(store.graph, store.line));
        else {
          const next = step && (linesTo(graph, step.id)[0]?.from ?? linesFrom(graph, step.id)[0]?.to);
          editing.remove(chosen);
          if (next) requestAnimationFrame(() => focus(next));
        }
        return true;
      }
      if (key === "Escape") {
        store.openStep(null);
        store.select([]);
        return true;
      }
      if (!step || target.closest("button")) return false;
      if (key === "Enter" || key === " ") store.openStep(step.id);
      else if (key === "F2" && !store.isLocked) store.openStep(step.id, "settings", NAME);
      else if (key.startsWith("Arrow")) focus(neighbour(step, key));
      else if (key === "+" && !store.isLocked) {
        const { left, bottom } = target.getBoundingClientRect();
        const spot = spotAfter(graph, kinds, step);
        if (spot) store.set({ adding: { spot, x: left, y: bottom } });
      } else return false;
      return true;
    };
    if (act()) {
      event.preventDefault();
      event.stopPropagation();
    }
  };

  const onDrop = (event: DragEvent) => {
    const kind = event.dataTransfer.getData(DRAGGED);
    if (!kind) return;
    event.preventDefault();
    const { x, y } = flow.screenToFlowPosition(
      { x: event.clientX - CARD_WIDTH / 2, y: event.clientY - 28 },
      { snapToGrid: true }
    );
    const below = lineAt(event.target);
    const onLine = store.graph.edges.find((each) => lineKey(each) === below);
    setNear(null);
    // A step that is let go beside another one's open way out is meant to follow it.
    const before = store.graph.nodes.find(
      (step) =>
        x - step.x > CARD_WIDTH - 40 &&
        x - step.x <= STEP_X + 60 &&
        Math.abs(y - step.y) < 60 &&
        linesFrom(store.graph, step.id).length === 0 &&
        (store.kinds.get(step.kind)?.ports.filter(({ key }) => key !== ERROR).length ?? 0) === 1
    );
    const isTrigger = store.kinds.get(kind)?.trigger;
    if (onLine && !isTrigger) store.add(kind, { line: onLine });
    else if (before && !isTrigger) {
      const port = mainPort(store.kinds.get(before.kind), before)!;
      store.add(kind, { after: { id: before.id, port }, at: { x, y } });
    } else store.add(kind, { at: { x, y } });
  };

  const isBig = graph.nodes.length >= MANY;
  return (
    // oxlint-disable-next-line jsx-a11y/no-static-element-interactions -- the keys work on the step that has the focus
    <div
      ref={box}
      dir="ltr"
      tabIndex={-1}
      className="pz-flow relative size-full bg-canvas outline-none"
      onKeyDown={onKeyDown}
    >
      <ReactFlow<StepNode, LineEdge>
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        aria-label={t("pz-flow:canvas.label")}
        ariaLabelConfig={{
          "node.a11yDescription.default": t(store.isLocked ? "pz-flow:canvas.keys_locked" : "pz-flow:canvas.keys"),
          "node.a11yDescription.keyboardDisabled": t(
            store.isLocked ? "pz-flow:canvas.keys_locked" : "pz-flow:canvas.keys"
          ),
          "minimap.ariaLabel": t("pz-flow:canvas.map"),
        }}
        fitView
        fitViewOptions={FIT}
        minZoom={0.2}
        maxZoom={1.5}
        snapToGrid
        snapGrid={GRID}
        nodesDraggable={!store.isLocked}
        nodesConnectable={!store.isLocked}
        connectionRadius={36}
        connectOnClick={false}
        deleteKeyCode={null}
        disableKeyboardA11y
        panOnScroll
        zoomOnDoubleClick={false}
        // The licence allows this. The project is named where this repository names the work of others.
        proOptions={{ hideAttribution: true }}
        onNodesChange={onNodesChange}
        onNodeClick={(event, { id }) => {
          if (!event.shiftKey && !event.ctrlKey && !event.metaKey) store.openStep(id);
        }}
        onPaneClick={() => {
          store.openStep(null);
          store.select([]);
          takeKeys();
        }}
        onSelectionEnd={takeKeys}
        onEdgeClick={(_, edge) => {
          if (!store.isLocked && edge.data) store.select([], edge.data.line);
          takeKeys();
        }}
        onEdgeMouseEnter={(_, edge) => setNear(edge.id)}
        onEdgeMouseLeave={() => setNear(null)}
        onNodeDragStop={keepPlaces}
        onSelectionDragStop={keepPlaces}
        isValidConnection={isValid}
        onConnect={(connection) => isValid(connection) && store.change(connect(store.graph, lineOf(connection)))}
        onReconnect={({ data }, connection) => {
          const rest = data && disconnect(store.graph, data.line);
          if (rest && mayConnect(rest, store.kinds, lineOf(connection)))
            store.change(connect(rest, lineOf(connection)));
        }}
        onConnectEnd={(event, { isValid: isDone, fromNode, fromHandle, toNode }) => {
          if (isDone || toNode || !fromNode || fromHandle?.type !== "source" || store.isLocked) return;
          const { clientX: x, clientY: y } = "changedTouches" in event ? event.changedTouches[0] : event;
          const at = flow.screenToFlowPosition({ x, y: y - 28 }, { snapToGrid: true });
          store.set({ adding: { spot: { after: { id: fromNode.id, port: fromHandle.id ?? "next" }, at }, x, y } });
        }}
        onDragOver={(event) => {
          if (!event.dataTransfer.types.includes(DRAGGED) || store.isLocked) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = "copy";
          setNear(lineAt(event.target));
        }}
        onDrop={onDrop}
      >
        <Background gap={20} size={1.5} />
        {(hasMap ?? isBig) && (
          <MiniMap
            position="bottom-left"
            pannable
            zoomable
            nodeBorderRadius={12}
            className="!m-3 !mb-15 overflow-hidden rounded-lg border border-subtle max-md:!hidden rtl:!right-0 rtl:!left-auto" // pz-physical: above the tools
            style={{ width: 168, height: 104 }}
          />
        )}
      </ReactFlow>
      <Tools fit={fit} tidyUp={tidyUp} hasMap={hasMap ?? isBig} showMap={setHasMap} />
      <p role="status" className="sr-only">
        {store.said || speaker.t("pz-flow:canvas.count", { n: graph.nodes.length })}
      </p>
    </div>
  );
});

function Tool({
  label,
  icon,
  ...button
}: {
  label: string;
  icon: IconGlyph;
  onClick: () => void;
  disabled?: boolean;
  "aria-pressed"?: boolean;
}) {
  return (
    <Tooltip label={label}>
      <IconButton variant="ghost" size="md" aria-label={label} icon={<Icon icon={icon} />} {...button} />
    </Tooltip>
  );
}

const Tools = observer(function Tools(props: {
  fit: () => void;
  tidyUp: () => void;
  hasMap: boolean;
  showMap: (show: boolean) => void;
}) {
  const { fit, tidyUp, hasMap, showMap } = props;
  const { t, currentLocale } = useTranslation();
  const store = useFlowStore();
  const flow = useReactFlow();
  const zoom = useStore(({ transform }) => transform[2]);
  const percent = new Intl.NumberFormat(currentLocale, { style: "percent", numberingSystem: "latn" }).format(zoom);
  const duration = calm();
  const divider = <span aria-hidden="true" className="mx-0.5 h-5 w-px bg-[var(--border-color-subtle-1)]" />;
  return (
    <div
      role="toolbar"
      aria-label={t("pz-flow:canvas.tools")}
      // The canvas never turns around, but the button of the assistant changes its side.
      className="absolute bottom-3 left-3 flex items-center rounded-lg border border-subtle bg-surface-1 p-0.5 shadow-raised-100 rtl:right-3 rtl:left-auto" // pz-physical
    >
      <Tool label={t("pz-flow:canvas.zoom_out")} icon={MinusOutline} onClick={() => void flow.zoomOut({ duration })} />
      <button
        type="button"
        aria-label={t("pz-flow:canvas.zoom_reset", { percent })}
        className="w-11 rounded-md py-1 text-center text-caption-md-regular text-secondary tabular-nums hover:bg-layer-transparent-hover focus-visible:outline-2 focus-visible:outline-accent-strong"
        onClick={() => void flow.zoomTo(1, { duration })}
      >
        {percent}
      </button>
      <Tool label={t("pz-flow:canvas.zoom_in")} icon={AddOutline} onClick={() => void flow.zoomIn({ duration })} />
      <Tool label={t("pz-flow:canvas.fit")} icon={FullScreenOutline} onClick={fit} />
      <Tool
        label={t("pz-flow:canvas.map")}
        icon={OverviewOutline}
        aria-pressed={hasMap}
        onClick={() => showMap(!hasMap)}
      />
      {!store.isLocked && (
        <>
          {divider}
          <Tool
            label={t("pz-flow:canvas.tidy")}
            icon={HierarchyOutline}
            onClick={tidyUp}
            disabled={store.graph.nodes.length < 2}
          />
          <Tool label={t("pz-flow:undo")} icon={UndoOutline} onClick={() => store.undo()} disabled={!store.canUndo} />
          <Tool label={t("pz-flow:redo")} icon={RedoOutline} onClick={() => store.redo()} disabled={!store.canRedo} />
        </>
      )}
    </div>
  );
});
