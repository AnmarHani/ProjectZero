// SPDX-License-Identifier: AGPL-3.0-only

import type { TMe } from "@/projectzero/services/me.service";

/** Making work from a template needs one of these somewhere: in the organization, a department or a project. */
const MAKES_WORK = new Set(["project.items.write", "org.project.create", "dept.structure.manage"]);

/** "Templates" shows for everyone who may create a work item or a project anywhere. */
export function mayUseTemplates(me: TMe | undefined): boolean {
  if (!me) return false;
  const { organization, departments, folders, projects } = me.permissions;
  return [
    organization,
    ...Object.values(departments),
    ...Object.values(folders ?? {}),
    ...Object.values(projects),
  ].some((held) => held.some((permission) => MAKES_WORK.has(permission)));
}
