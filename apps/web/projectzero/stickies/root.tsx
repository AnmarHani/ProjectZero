// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef } from "react";
import type { FocusEvent, KeyboardEvent } from "react";
import { Popover } from "@base-ui/react/popover";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import { createPortal } from "react-dom";
import useSWR from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser } from "@/hooks/store/user";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { FloatingSticky } from "./floating-sticky";

/**
 * Every window of the app (they all have 50) and every panel lies below these, and only toasts (60) lie above. A window
 * that is open leaves elements with `aria-live` usable for screen readers, and does not close for a press or a key in
 * them: see the two `data-` names in Plane's outside click and in the panel of a request.
 */
const FLOATS = {
  "aria-live": "off",
  "data-floating-stickies": "",
  "data-prevent-outside-click": "",
  "data-own-escape": "",
} as const;

/** The stickies that float, once for every page behind sign-in. */
export const ProjectZeroStickiesRoot = observer(function ProjectZeroStickiesRoot() {
  const { stickies: floating } = useProjectZero();
  const { data: user } = useUser();
  const { currentWorkspace, workspaces } = useWorkspace();
  const { t } = useTranslation();
  /** Where the focus was before it came into a sticky. */
  const cameFrom = useRef<HTMLElement | null>(null);
  const { refusal } = floating;
  // The pages of a person's own settings do not name it.
  const slug = (currentWorkspace ?? Object.values(workspaces ?? {})[0])?.slug;

  useSWR(user && slug ? `pz-floating-stickies:${user.id}:${slug}` : null, slug ? () => floating.load(slug) : null, {
    revalidateIfStale: true,
    revalidateOnFocus: true,
    revalidateOnReconnect: true,
  });

  useEffect(() => {
    const { measure, readHidden, sendLast } = floating;
    measure();
    window.addEventListener("resize", measure);
    window.addEventListener("storage", readHidden);
    window.addEventListener("pagehide", sendLast);
    return () => {
      window.removeEventListener("resize", measure);
      window.removeEventListener("storage", readHidden);
      window.removeEventListener("pagehide", sendLast);
    };
  }, [floating]);

  useEffect(() => {
    if (!refusal) return;
    setToast({
      type: "error",
      title: t("pz-stickies:not_saved.title"),
      message: refusal.reason || t("pz-stickies:not_saved.text"),
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- one toast for each refusal
  }, [refusal]);

  const onFocus = (event: FocusEvent) => {
    const from = event.relatedTarget;
    if (from instanceof HTMLElement && !from.closest("[data-floating-stickies]")) cameFrom.current = from;
  };
  const leave = () => {
    if (cameFrom.current?.isConnected) cameFrom.current.focus();
    else if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
  };
  /** The page and the windows below do not hear the keys, so Escape closes none of them and an arrow moves nothing. */
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.ctrlKey || event.metaKey) return;
    event.stopPropagation();
    if (event.key === "Escape") leave();
  };

  const shown = floating.shown();
  if (!user || !slug || !shown.length) return null;
  const order = sortBy(shown, ({ pin }) => pin.order);
  return (
    // Menus, tooltips and questions open inside the portal of the popup that they belong to. This one is never seen. It
    // only gives those of the stickies a place above them.
    <Popover.Root open onOpenChange={(_, details) => (details.cancel(), details.allowPropagation())}>
      <Popover.Portal className="pointer-events-none fixed inset-0 z-[56] *:pointer-events-auto" {...FLOATS}>
        {createPortal(
          <div
            role="presentation"
            className="pointer-events-none fixed inset-0 z-[55] print:hidden"
            onFocusCapture={onFocus}
            onKeyDown={onKeyDown}
            {...FLOATS}
          >
            {shown.map((sticky) => (
              <FloatingSticky
                key={sticky.id}
                sticky={sticky}
                slug={slug}
                level={1 + order.indexOf(sticky)}
                onLeave={leave}
              />
            ))}
            <p role="status" className="sr-only">
              {floating.said}
            </p>
          </div>,
          document.body
        )}
      </Popover.Portal>
    </Popover.Root>
  );
});
