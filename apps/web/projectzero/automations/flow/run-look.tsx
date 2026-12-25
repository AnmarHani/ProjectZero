// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { IconGlyph } from "@makeplane/propel/components/icon";
import {
  CloseCircleFilled,
  HourglassOutline,
  LoadingOutline,
  MinusOutline,
  StopCircleOutline,
  TickCircleFilled,
} from "@makeplane/propel/icons";
import { cn } from "@plane/utils";
import type { Outcome } from "../model";

const LOOKS: Record<Outcome, { icon: IconGlyph; color: string }> = {
  running: { icon: LoadingOutline, color: "text-accent-primary motion-safe:animate-spin" },
  waiting: { icon: HourglassOutline, color: "text-warning-primary" },
  done: { icon: TickCircleFilled, color: "text-success-primary" },
  failed: { icon: CloseCircleFilled, color: "text-danger-primary" },
  stopped: { icon: StopCircleOutline, color: "text-tertiary" },
  cancelled: { icon: StopCircleOutline, color: "text-tertiary" },
  skipped: { icon: MinusOutline, color: "text-tertiary" },
};

/** How a run or one of its steps ended. The word for it stands beside it or in the name of what holds it. */
export function OutcomeIcon({ outcome, className }: { outcome: Outcome; className?: string }) {
  const { icon: Glyph, color } = LOOKS[outcome];
  return <Glyph aria-hidden="true" className={cn("size-4 shrink-0", color, className)} />;
}
