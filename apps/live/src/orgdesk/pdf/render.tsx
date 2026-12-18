// SPDX-License-Identifier: AGPL-3.0-only

import { renderToBuffer } from "@react-pdf/renderer";
import { ReportDocument } from "./document";
import { registerFonts } from "./fonts";
import type { Report } from "./model";

export const TIME_LIMIT = 20_000;

/** Raised when a PDF took longer than the limit. The API answers that it could not be made. */
export class RenderTimeout extends Error {}

let queue: Promise<unknown> = Promise.resolve();

/**
 * The PDF of a checked report. One is made at a time, as Plane makes the PDF of a page, so that a burst of exports
 * cannot hold up the pages that people are editing for long; whoever waits longer than the limit is answered.
 */
export function renderReport(report: Report, limit = TIME_LIMIT): Promise<Buffer> {
  const made = queue.then(() => {
    registerFonts();
    return renderToBuffer(<ReportDocument report={report} />);
  });
  queue = made.catch(() => undefined);
  let timer: NodeJS.Timeout | undefined;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new RenderTimeout()), limit);
  });
  return Promise.race([made, late]).finally(() => clearTimeout(timer));
}
