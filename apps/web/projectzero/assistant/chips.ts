// SPDX-License-Identifier: AGPL-3.0-only

/** Offer only working examples the person can use. The server checks permissions again on every action. */
export type TExample =
  | "draft_request"
  | "summarize"
  | "split"
  | "stickies"
  | "overdue"
  | "request"
  | "task"
  | "approvals"
  | "use_template"
  | "new_template"
  | "work_item";

const LIST =
  /^\/[^/]+\/(?:projects\/[^/]+\/(?:issues|(?:cycles|modules|views)\/[^/]+)|workspace-views(?:\/[^/]+)?)\/?$/;

export const examplesFor = (pathname: string, actions: string[]): TExample[] => {
  const examples: TExample[] = ["overdue", "request"];
  if (actions.includes("personal.create")) {
    examples.unshift("stickies");
    examples.splice(1, 0, LIST.test(pathname) && actions.includes("item.create") ? "work_item" : "task");
  }
  if (actions.includes("request.approve")) examples.unshift("approvals");
  if (actions.includes("template.use")) examples.push("use_template");
  if (actions.includes("template.create")) examples.push("new_template");
  if (actions.includes("request.draft") && /^\/[^/]+\/(?:portal|requests|profile)(?:\/|$)/.test(pathname))
    examples.unshift("draft_request");
  if (/^\/[^/]+\/(?:browse\/[^/]+|projects\/[^/]+\/issues\/[^/]+)\/?$/.test(pathname)) {
    if (actions.includes("item.create")) examples.unshift("split");
    examples.unshift("summarize");
  }
  return examples;
};
