/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// PROJECTZERO-PATCH(A8) begin
import { registerToastTranslator } from "@plane/blocks/toast";
import { initPromise, literal, registerTextRewrite } from "@plane/i18n";
import { withProductName } from "@plane/utils";
// PROJECTZERO-PATCH(A8) end
import { startTransition, StrictMode } from "react";
import { hydrateRoot } from "react-dom/client";
import { HydratedRouter } from "react-router/dom";

// PROJECTZERO-PATCH(A8) begin: as in apps/web, the page waits for its texts
registerTextRewrite((text) => withProductName(text));
registerToastTranslator(literal);

void initPromise
  .catch(() => {})
  .then(() =>
    startTransition(() => {
      hydrateRoot(
        document,
        <StrictMode>
          <HydratedRouter />
        </StrictMode>
      );
    })
  );
// PROJECTZERO-PATCH(A8) end
