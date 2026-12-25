/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { range } from "lodash-es";
// ui
import { Loader } from "@plane/blocks/skeleton";

export function QuickLinksWidgetLoader() {
  return (
    // PROJECTZERO-PATCH(W30): rows
    <Loader className="flex w-full flex-col gap-3 px-page-x py-3">
      {range(3).map((index) => (
        <Loader.Item key={index} height="20px" width="100%" />
      ))}
    </Loader>
  );
}
