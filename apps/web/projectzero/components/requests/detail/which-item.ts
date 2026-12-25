// SPDX-License-Identifier: AGPL-3.0-only

/** Whether the code in an address such as `/browse/IT-142` names a project of the person, which is Plane's, or
 * something to ask our server for first. */
export const whichItem = (identifier: string, joinedProjectIdentifiers: string[]): "plane" | "ask" =>
  joinedProjectIdentifiers.some((joined) => joined.toUpperCase() === identifier.toUpperCase()) ? "plane" : "ask";

/** The page of a request, at the address Plane gives every work item. */
export const requestHref = (workspaceSlug: string, number: string) => `/${workspaceSlug}/browse/${number}/`;
