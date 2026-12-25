// SPDX-License-Identifier: AGPL-3.0-only

import { EmptyStateCompact } from "@plane/blocks/empty-state";

/** In place of a form whose settings the server did not give. */
export function NotLoaded({ onRetry }: { onRetry: () => void }) {
  return (
    <EmptyStateCompact
      assetKey="unknown"
      title="The settings could not be loaded"
      rootClassName="rounded-lg border border-subtle py-10"
      actions={[{ label: "Retry", onClick: onRetry, variant: "secondary" }]}
    />
  );
}
