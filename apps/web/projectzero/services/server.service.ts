// SPDX-License-Identifier: AGPL-3.0-only

import type { TBackups } from "./jobs.service";
import { PzApiService } from "./pz-api.service";

/** In the order in which they are done. */
export const UPDATE_STEPS = ["check", "pull", "drain", "backup", "migrate", "start", "health"] as const;
export type TUpdateStep = (typeof UPDATE_STEPS)[number] | "rollback";

export type TUpdate = {
  id: string;
  version: string;
  from: string | null;
  state: "waiting" | "running" | "done" | "failed" | "rolled_back";
  step: TUpdateStep | null;
  at: string;
  /** What the updater says about it, as it wrote it. */
  message: string;
};

export type TReleases = {
  /** The version that runs. Empty when it is not a released one. */
  version: string;
  state: "unknown" | "unchecked" | "current" | "newer";
  /** `next` is the version to install now: this one, or one that has to come before it. */
  latest: { version: string; notes_url: string; next: string; is_major: boolean } | null;
  check: { automatic: boolean; checked_at: string | null; problem: string | null };
};

export type TUpdateAnswer = {
  version: string;
  /** "away" when it should be there and does not answer. */
  updater: "here" | "away" | "none";
  update: TUpdate | null;
};

export const SERVICES = ["database", "cache", "broker", "storage"] as const;

export type TServer = TReleases &
  TUpdateAnswer & {
    https: {
      /** Who takes care of HTTPS: something in front of the server, the server itself, or a certificate in files. */
      way: "proxy" | "auto" | "files";
      domain: string;
      is_on: boolean;
      certificate: { issuer: string; expires_at: string } | null;
    };
    backups: TBackups;
    memory: { total: number | null; available: number | null };
    disk: { total: number; free: number } | null;
    services: Record<(typeof SERVICES)[number], boolean>;
  };

class ServerService extends PzApiService {
  load = () => this.call<TServer>("get", "/settings/server/");
  releases = () => this.call<TReleases>("get", "/settings/server/releases/");
  checkNow = () => this.call<TReleases>("post", "/settings/server/releases/");
  checkDaily = (automatic: boolean) => this.call<TReleases>("put", "/settings/server/releases/", { automatic });
  update = () => this.call<TUpdateAnswer>("get", "/settings/server/update/");
  startUpdate = (version: string) => this.call<TUpdateAnswer>("post", "/settings/server/update/", { version });
}

export const serverService = new ServerService();
