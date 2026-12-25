// SPDX-License-Identifier: AGPL-3.0-only

import type { TProjectZeroNotice } from "@plane/types";

/** Whether opening a notice marks it read. One that asks the reader to do something stays unread until it is done. */
export const readWhenOpened = (notice: TProjectZeroNotice, readAt: string | null | undefined): boolean =>
  !readAt && !notice.until_done;

/** Whether the inbox asks the server again when the reader leaves a notice: they may have just done what it asked. */
export const askAgainWhenLeft = (notice: TProjectZeroNotice, readAt: string | null | undefined): boolean =>
  !readAt && !!notice.until_done;
