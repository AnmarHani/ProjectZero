// SPDX-License-Identifier: AGPL-3.0-only

/**
 * What a role can already hold on the server for features that are still to come. The screens leave it out until then.
 * Take a line away together with building its feature, and add its text to `roles.json`.
 */
export const NOT_BUILT_YET = new Set([
  "org.clients.manage",
  "project.fields.manage",
  "project.automation.manage",
  "project.import",
  "project.baseline.manage",
  "project.time.log",
  "project.time.manage",
]);

export const textOf = (permission: string) => `pz-roles:permission.${permission}`;
