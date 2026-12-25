// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import type { ReactNode } from "react";
import { useBottomEdge } from "@/projectzero/assistant/use-bottom-edge";

/** Nobody has read a request this fast. The second press of a double click lands on the request that opens next. */
const TOO_FAST = 1000;

type Props = { label: string; children: ReactNode };

/** What every bar at the bottom edge of the panel and of the page stands in. Its content goes by the width of the bar
 * (`@max-md:`), not of the window: beside Plane's open sidebar the page is narrow on a large screen too. */
export function RequestBarFrame({ label, children }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const [shownAt] = useState(() => Date.now());

  useBottomEdge(frame);

  return (
    <div
      ref={frame}
      role="group"
      aria-label={label}
      tabIndex={-1}
      onClickCapture={(event) => {
        // A key always means the button that has the focus. It counts no clicks.
        if (event.detail === 0 || Date.now() - shownAt > TOO_FAST) return;
        event.preventDefault();
        event.stopPropagation();
      }}
      className="@container shrink-0 border-t border-subtle bg-surface-1 px-8 py-4 text-body-xs-regular text-secondary outline-none max-md:px-4"
    >
      {children}
    </div>
  );
}
