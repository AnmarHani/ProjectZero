// SPDX-License-Identifier: AGPL-3.0-only

import type { TRequestDetail, TRequestPage, TWorkTab } from "@/orgdesk/components/requests/types";
import { OdApiService } from "./od-api.service";

class RequestService extends OdApiService {
  /** What the person asked for, the newest first, 100 at a time. */
  mine = (cursor = "0") => this.call<TRequestPage>("get", `/me/requests/?per_page=100&cursor=${cursor}`);
  /** By its ID or its number. */
  find = (ref: string) => this.call<TRequestDetail>("get", `/requests/${encodeURIComponent(ref)}/`);
  cancel = (id: string) => this.call<unknown>("post", `/requests/${id}/cancel/`);
  workTabs = () => this.call<{ tabs: TWorkTab[]; sidebar_count: number }>("get", "/me/work-tabs/");
}

export const requestService = new RequestService();
