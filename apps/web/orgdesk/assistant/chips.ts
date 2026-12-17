// SPDX-License-Identifier: AGPL-3.0-only

/** The keys of the texts under `od-assistant:example`. */
export type TExample = "stickies" | "overdue" | "request" | "summarize" | "split" | "change";

/** The pages that list work items: of a project, of a cycle, a module or a view, and of the whole organization. */
const LIST = /^\/[^/]+\/(projects\/[^/]+\/(issues|(cycles|modules|views)\/[^/]+)|workspace-views(\/[^/]+)?)\/?$/;
const WORK_ITEM = /^\/[^/]+\/browse\/[^/]+\/?$/;

/** What an empty panel offers to ask on this page. */
export const examplesFor = (pathname: string): TExample[] => {
  if (WORK_ITEM.test(pathname)) return ["summarize", "split", "request"];
  if (LIST.test(pathname)) return ["change", "overdue", "request"];
  return ["stickies", "overdue", "request"];
};
