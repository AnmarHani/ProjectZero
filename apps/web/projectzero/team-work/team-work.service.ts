// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { TCommand, TGroup, TTarget, TTeam, TTeamState } from "./commands";

export type TScope = { project: string } | { type: string };
export type TOption = TTeam & { department?: TTeam | null };
class TeamWorkService extends PzApiService {
  options = (scope: TScope) => this.call<TOption[]>("get", "/items/team-options/", undefined, { params: scope });
  task = (issue: string) => this.call<TTeamState>("get", `/items/${issue}/team/`);
  mine = () => this.call<{ teams: TGroup[] }>("get", "/me/team-work/").then(({ teams }) => teams);
  set = ({ id, kind }: TTarget, team: string | null) =>
    kind === "task"
      ? this.call<TTeamState>("put", `/items/${id}/team/`, { team })
      : this.call<void>("post", `/requests/${id}/give-to-team/`, { team });
  act = ({ id, kind }: TTarget, command: TCommand) =>
    kind === "task"
      ? this.call<TTeamState>("post", `/items/${id}/team/${command}/`)
      : this.call<void>("post", `/requests/${id}/${command}/`);
}
export const teamWork = new TeamWorkService();
