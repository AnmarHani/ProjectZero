// SPDX-License-Identifier: AGPL-3.0-only

import { TickCircleOutline, UserMinusOutline, UserPlusOutline } from "@makeplane/propel/icons";
import { resolveService } from "@/orgdesk/services/resolve.service";
import type { REQUEST_ACTIONS } from "../detail/actions";
import { IsItFixedBar } from "./is-it-fixed";

/** What those who resolve a request do with it, and what its requester answers. The other keys have their controls in
 * the property row. */
export const RESOLVE_ACTIONS: typeof REQUEST_ACTIONS = [
  {
    key: "take",
    place: "button",
    label: "od-to-resolve:take",
    icon: UserPlusOutline,
    isMain: true,
    run: ({ id }) => resolveService.take(id),
  },
  {
    key: "resolve",
    place: "button",
    onlyWith: "release",
    label: "od-to-resolve:resolve",
    icon: TickCircleOutline,
    isMain: true,
    run: ({ id }) => resolveService.resolve(id),
  },
  {
    key: "release",
    place: "menu",
    label: "od-to-resolve:release",
    icon: UserMinusOutline,
    run: ({ id }) => resolveService.release(id),
  },
  { key: "confirm", place: "bar", Component: IsItFixedBar },
];
