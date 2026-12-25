// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssuePriorities } from "@plane/types";
import type { TRequestPage, TRequestRow, TRequestStatus, TResolveRow } from "@/projectzero/components/requests/types";
import { PzApiService } from "./pz-api.service";

/** What happens to a request between Open and Closed. Each command gives the request as it is afterwards. */
class ResolveService extends PzApiService {
  private command = (id: string, name: string, body?: object) =>
    this.call<TRequestRow>("post", `/requests/${id}/${name}/`, body);

  /** What the person has to resolve or may take, 100 at a time. */
  list = (cursor = "0") => this.call<TRequestPage<TResolveRow>>("get", `/me/to-resolve/?per_page=100&cursor=${cursor}`);
  take = (id: string) => this.command(id, "take");
  release = (id: string) => this.command(id, "release");
  assign = (id: string, resolver: string | null) => this.command(id, "assign", { resolver });
  setPriority = (id: string, priority: TIssuePriorities) => this.command(id, "priority", { priority });
  /** `own` is the ID of one of the department's own statuses that means the same. */
  setStatus = (id: string, status: TRequestStatus, own?: string) => this.command(id, "status", { status, id: own });
  resolve = (id: string) => this.command(id, "resolve");
  confirm = (id: string) => this.command(id, "confirm");
  reopen = (id: string) => this.command(id, "reopen");
  /** With the org admins, who cannot read it otherwise. Without a reason the server asks for one. */
  share = (id: string, reason?: string) => this.command(id, "share", { reason });
  unshare = (id: string) => this.command(id, "unshare");
}

export const resolveService = new ResolveService();
