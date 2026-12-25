/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { TEntry } from "@/projectzero/services/access.service";
import type { TDocQuery } from "./directory";

export type TDocRow = {
  id: string;
  name: string;
  updated_at: string;
  is_private: boolean;
  has_audience?: boolean;
  is_favorite: boolean;
  is_mine: boolean;
  owner_label: string | null;
  project: { id: string; identifier: string; label: string };
};

export type TDocPage = { results: TDocRow[]; total: number; next_page: number | null };
export type TDocShareMode = "private" | "project" | "audience";
export type TDocSharing = { sharing: TDocShareMode; audience: TEntry[]; can_share: boolean };

class DocsService extends PzApiService {
  sharing = (page: string, project: string) =>
    this.call<TDocSharing>("get", `/docs/${page}/sharing/`, undefined, {
      params: { project },
    });

  share = (page: string, project: string, data: { sharing: TDocShareMode; audience: Pick<TEntry, "kind" | "id">[] }) =>
    this.call<TDocSharing>("put", `/docs/${page}/sharing/`, data, { params: { project } });

  list({ tab, page, q, project }: TDocQuery) {
    return this.call<TDocPage>("get", "/docs/", undefined, {
      params: { tab, page, q: q.trim() || undefined, project: project ?? undefined },
    });
  }
}

export const docsService = new DocsService();
