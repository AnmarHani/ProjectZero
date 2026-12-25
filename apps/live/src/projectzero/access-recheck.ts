// SPDX-License-Identifier: AGPL-3.0-only

import type { Connection, Extension, Hocuspocus, onConfigurePayload } from "@hocuspocus/server";
import { logger } from "@plane/logger";
import { AppError } from "@/lib/errors";
import { UserService } from "@/services/user.service";
import type { HocusPocusServerContext } from "@/types";

const EVERY = 60_000;
const MOST_FAILURES = 5;
// Signed out or deactivated, or no longer allowed to open the page.
const REFUSED = new Set([401, 403, 404]);

const end = (connection: Connection) => connection.close({ code: 4403, reason: "access-ended" });

/**
 * Plane checks access to a page only when its connection opens. This asks again every minute, so that whoever lost
 * access stops receiving the page. It closes that one connection, unlike a force close, which pauses everyone.
 */
export function accessRecheck(): Extension {
  const users = new UserService();
  // How often in a row the API gave no answer about a connection.
  const failures = new WeakMap<Connection, number>();
  let timer: NodeJS.Timeout | undefined;

  async function check(connection: Connection) {
    const { cookie, workspaceSlug } = connection.context as HocusPocusServerContext;
    try {
      const access = await users.getPageAccess(cookie, workspaceSlug ?? "", connection.document.name, "view");
      if (typeof access.read_only !== "boolean") throw new AppError("The API did not say what is allowed");
      connection.readOnly = access.read_only;
      failures.delete(connection);
    } catch (error) {
      const { statusCode, message } = new AppError(error);
      const count = (failures.get(connection) ?? 0) + 1;
      failures.set(connection, count);
      if (statusCode && REFUSED.has(statusCode)) return end(connection);
      logger.warn(`Access to a page could not be checked again (${count} in a row): ${message}`);
      if (count >= MOST_FAILURES) end(connection);
    }
  }

  const checkAll = (instance: Hocuspocus) =>
    Promise.all([...instance.documents.values()].flatMap((document) => document.getConnections().map(check)));

  return {
    extensionName: "projectzero-access-recheck",
    async onConfigure({ instance }: onConfigurePayload) {
      timer = setInterval(() => void checkAll(instance), EVERY);
      timer.unref(); // It must not keep a server alive that is shutting down.
    },
    async onDestroy() {
      clearInterval(timer);
    },
  };
}
