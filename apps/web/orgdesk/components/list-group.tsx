// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { ChevronRightOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { cn } from "@plane/utils";

type Props = { name: string; heading: ReactNode; isExpanded: boolean; onToggle: () => void; children: ReactNode };

/** A group of rows with Plane's group header, which folds them away. */
export function ListGroup({ name, heading, isExpanded, onToggle, children }: Props) {
  return (
    <section aria-label={name}>
      <Row className="sticky top-0 z-[2] w-full border-b border-subtle bg-layer-1 py-1 hover:bg-layer-1-hover">
        <button
          type="button"
          aria-expanded={isExpanded}
          onClick={onToggle}
          className="flex w-full cursor-pointer items-center gap-2 rounded-xs py-1.5 text-start outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
        >
          <ChevronRightOutline
            aria-hidden="true"
            className={cn("size-3.5 text-tertiary", isExpanded ? "rotate-90" : "rtl:rotate-180")}
          />
          {heading}
        </button>
      </Row>
      {isExpanded && children}
    </section>
  );
}
