// SPDX-License-Identifier: AGPL-3.0-only

/** Plane's features that our server refuses (`projectzero/org/gate/disabled.py`), so the menus do not offer them. */

/** A page that anybody on the internet can open. */
export const CAN_PUBLISH_PROJECTS: boolean = false;
/** People join and leave through managers, never by themselves. */
export const CAN_LEAVE_PROJECTS: boolean = false;
