/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Link } from "react-router";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useBrand } from "@plane/utils"; // PROJECTZERO-PATCH(A5)

function PageNotFound() {
  const { product_name } = useBrand(); // PROJECTZERO-PATCH(A5)
  return (
    <div className="h-screen w-full overflow-hidden bg-surface-1 p-4">
      <EmptyStateDetailed
        align="center"
        assetKey="error-404"
        assetClassName="size-40"
        // PROJECTZERO-PATCH(A5) begin
        title="This page does not exist"
        description={`The console holds only what helps when nobody can sign in. Email, AI and everything else are in ${product_name}, under Settings.`}
        // PROJECTZERO-PATCH(A5) end
        customButton={
          <Button
            variant="primary"
            size="lg"
            stretch="auto"
            nativeButton={false}
            render={<Link to="/general/" />}
            label="Back to General" // PROJECTZERO-PATCH(A5)
          />
        }
      />
    </div>
  );
}

export default PageNotFound;
