/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { APIService as BaseService, isHttpError } from "@plane/services";

export abstract class APIService extends BaseService {
  protected override failure(error: unknown) {
    if (isHttpError(error) && error.status === 401) {
      const currentPath = window.location.pathname;
      // The entry page ("/") runs its own current-user request on mount;
      // when the session is expired that request 401s too, and redirecting
      // "/" to "/?next_path=/" reloads the page in an endless loop instead of
      // letting the sign-in screen render. Only bounce away from private
      // routes.
      // The query string goes along too: an invite link keeps its
      // invitation id and token there, and they have to survive sign-in.
      if (currentPath !== "/") {
        window.location.replace(
          `/${currentPath ? `?next_path=${encodeURIComponent(currentPath + window.location.search)}` : ``}`
        );
      }
    }
    return error;
  }
}
