// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { CSSProperties, KeyboardEvent } from "react";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronDownOutline, DragHorizontalOutline, MinusOutline, PinFilled } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { STICKY_COLORS_LIST } from "@/components/editor/sticky-editor/color-palette";
import { StickyNote } from "@/components/stickies/sticky";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { firstLineOf } from "./first-line";
import type { TFloating } from "./floating.store";
import { FloatingStickyMenu } from "./menu";
import { boxOf, grown, inside, resized, shareOf, sizeOf, snapped } from "./place";
import type { TBox, TSides } from "./place";
import { usePull } from "./use-pull";
import type { TPull } from "./use-pull";

const ARROWS: Record<string, [x: number, y: number]> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};
const STEP = 8;
/** One press of an arrow key is often followed by the next. */
const KEYS_REST = 600;
/** Longer than it takes to glide to where it lands. */
const SETTLED = 200;

/** In a lower sticky, the row of buttons would leave one line of text. The menu has the same. */
const TOOLBAR_FROM = 160;

const ACROSS = [-1, 0, 1] as const;
const HANDLES: TSides[] = ACROSS.flatMap((x) => ACROSS.map((y) => ({ x, y }))).filter(({ x, y }) => x || y);
const EDGE = 8;
const CORNER = 16;

const cursorOf = ({ x, y }: TSides) => {
  if (x && y) return x === y ? "nwse-resize" : "nesw-resize";
  return x ? "ew-resize" : "ns-resize";
};
/** Half of it lies outside the sticky. Left and right are those of the screen, so these are not classes. */
const styleOf = (sides: TSides): CSSProperties => {
  const size = sides.x && sides.y ? CORNER : EDGE;
  const along = (side: -1 | 0 | 1, start: string, end: string, length: string) => {
    if (side) return { [side < 0 ? start : end]: -EDGE / 2, [length]: size };
    return { [start]: CORNER - EDGE / 2, [end]: CORNER - EDGE / 2 };
  };
  return {
    cursor: cursorOf(sides),
    ...along(sides.x, "left", "right", "width"),
    ...along(sides.y, "top", "bottom", "height"),
  };
};

const at = ({ left, top, width, height }: TBox): CSSProperties => ({
  left: 0,
  top: 0,
  width,
  height,
  transform: `translate(${left}px, ${top}px)`,
});

type TResizeHandleProps = { sides: TSides; onPull: (pull: TPull) => void; onEnd: (pull: TPull | null) => void };

function ResizeHandle({ sides, onPull, onEnd }: TResizeHandleProps) {
  const pull = usePull(onPull, onEnd);
  return (
    <div
      aria-hidden
      className="absolute touch-none pointer-coarse:after:absolute pointer-coarse:after:-inset-2"
      style={styleOf(sides)}
      {...pull}
    />
  );
}

type TProps = { sticky: TFloating; slug: string; level: number; onLeave: () => void };

/** A sticky over the page: Plane's card under a top edge that moves it. */
export const FloatingSticky = observer(function FloatingSticky({ sticky, slug, level, onLeave }: TProps) {
  const { stickies: floating } = useProjectZero();
  const { t } = useTranslation();
  const hint = useId();
  const handle = useRef<HTMLButtonElement>(null);
  const [pulled, setPulled] = useState<{ box: TBox; landing?: TBox } | null>(null);
  const [isSettling, setIsSettling] = useState(false);
  const { id, pin, description_html, background_color } = sticky;
  const { area } = floating;
  const box = boxOf(pin, area);
  const text = useMemo(() => firstLineOf(description_html), [description_html]);
  const color = STICKY_COLORS_LIST.find(({ key }) => key === background_color) ?? STICKY_COLORS_LIST[0];

  useEffect(() => {
    if (floating.justPinned !== id) return;
    floating.justPinned = null;
    handle.current?.focus();
  }, [floating, id]);

  const put = (place: TBox, delay = 0) => {
    const { width, height } = place;
    const size = { ...(width !== box.width && { width }), ...(height !== box.height && { height }) };
    void floating.change(id, { ...shareOf(place, area), ...size }, delay);
  };
  const movedBy = ({ dx, dy }: TPull) => inside({ ...box, left: box.left + dx, top: box.top + dy }, area);
  const landingOf = (pull: TPull) => {
    if (pull.isFree) return movedBy(pull);
    const others = floating.all().filter((other) => other.id !== id);
    return snapped(
      movedBy(pull),
      others.map((other) => boxOf(other.pin, area)),
      area
    );
  };
  const topEdge = usePull(
    (pull) => {
      floating.hold(id);
      setPulled({ box: movedBy(pull), landing: landingOf(pull) });
    },
    (pull) => {
      setPulled(null);
      setIsSettling(true);
      window.setTimeout(() => setIsSettling(false), SETTLED);
      if (pull) put(landingOf(pull));
    }
  );
  const resizedBy = (sides: TSides, { dx, dy }: TPull) => resized(box, sides, dx, dy, area);

  const onKeyDown = (event: KeyboardEvent) => {
    const arrow = ARROWS[event.key];
    if (!arrow) return;
    event.preventDefault();
    const [dx, dy] = arrow.map((way) => way * STEP);
    const place = event.shiftKey
      ? grown(box, dx, pin.folded ? 0 : dy, area)
      : inside({ ...box, left: box.left + dx, top: box.top + dy }, area);
    put(place, KEYS_REST);
    const { left, top, width, height } = place;
    floating.say(
      event.shiftKey ? t("pz-stickies:sized", { width, height }) : t("pz-stickies:moved", { x: left, y: top })
    );
  };

  /** The top edge stays under the pointer. */
  const fold = () => {
    const folded = !pin.folded;
    const place = inside({ ...box, ...sizeOf({ ...pin, folded }, area) }, area);
    void floating.change(id, { folded, ...shareOf(place, area) });
  };

  return (
    <>
      {pulled?.landing && (
        <div
          aria-hidden
          className="absolute rounded-lg bg-accent-primary/10 outline-2 outline-offset-2 outline-accent-strong"
          style={{ ...at(pulled.landing), zIndex: 19 }}
        />
      )}
      <div
        role="group"
        aria-label={text ? t("pz-stickies:named", { text }) : t("pz-stickies:sticky")}
        className={cn(
          "group/float pointer-events-auto absolute flex flex-col rounded-lg border border-subtle shadow-raised-200",
          pulled?.landing && "shadow-overlay-200",
          isSettling && "motion-safe:transition-transform motion-safe:duration-150 motion-safe:ease-out"
        )}
        style={{ ...at(pulled?.box ?? box), zIndex: pulled ? 20 : level, backgroundColor: color.backgroundColor }}
        onPointerDownCapture={() => floating.raise(id)}
        onFocusCapture={() => floating.raise(id)}
      >
        <div className="relative flex h-[34px] shrink-0 items-center gap-0.5 pe-1.5">
          <button
            ref={handle}
            type="button"
            className="h-full min-w-0 flex-1 cursor-grab touch-none rounded-t-lg ps-4 pe-1 text-start text-body-sm-regular select-none active:cursor-grabbing"
            aria-label={text ? t("pz-stickies:handle_named", { text }) : t("pz-stickies:handle")}
            aria-describedby={hint}
            onKeyDown={onKeyDown}
            {...topEdge}
          >
            {pin.folded && (
              <span dir="auto" className="block truncate">
                {text}
              </span>
            )}
          </button>
          <span id={hint} hidden>
            {t("pz-stickies:handle_hint")}
          </span>
          {!pin.folded && (
            <DragHorizontalOutline
              aria-hidden
              className="pointer-events-none absolute inset-x-0 mx-auto size-4 text-icon-tertiary opacity-0 transition-opacity group-hover/float:opacity-100 pointer-coarse:opacity-100"
            />
          )}
          <span className="flex shrink-0 opacity-0 transition-opacity group-focus-within/float:opacity-100 group-hover/float:opacity-100 has-[[data-popup-open]]:opacity-100 pointer-coarse:opacity-100">
            <FloatingStickyMenu sticky={sticky} slug={slug} onFold={fold} onLeave={onLeave} />
            <IconButton
              variant="ghost"
              size="xs"
              icon={<Icon icon={pin.folded ? ChevronDownOutline : MinusOutline} />}
              aria-label={t(pin.folded ? "pz-stickies:unfold" : "pz-stickies:fold")}
              aria-expanded={!pin.folded}
              onClick={fold}
            />
          </span>
          <IconButton
            variant="ghost"
            size="xs"
            icon={<Icon icon={PinFilled} />}
            aria-label={t("pz-stickies:unpin")}
            onClick={() => {
              void floating.unpin(id);
              onLeave();
            }}
          />
        </div>
        {/* It stays in the page when it is folded, with what can be undone in it. */}
        <div className={cn("min-h-0 flex-1", pin.folded && "hidden")}>
          <StickyNote workspaceSlug={slug} stickyId={id} isFloating showToolbar={pin.height >= TOOLBAR_FROM} />
        </div>
        {HANDLES.filter(({ y }) => !pin.folded || !y).map((sides) => (
          <ResizeHandle
            key={`${sides.x} ${sides.y}`}
            sides={sides}
            onPull={(pull) => {
              floating.hold(id);
              setPulled({ box: resizedBy(sides, pull) });
            }}
            onEnd={(pull) => {
              setPulled(null);
              if (pull) put(resizedBy(sides, pull));
            }}
          />
        ))}
      </div>
    </>
  );
});
