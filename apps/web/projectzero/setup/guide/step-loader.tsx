// SPDX-License-Identifier: AGPL-3.0-only

import { Loader } from "@plane/blocks/skeleton";

export const StepLoader = () => (
  <Loader className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-5 px-5">
    <Loader.Item height="36px" width="60%" />
    <Loader.Item height="48px" width="100%" />
    <Loader.Item height="48px" width="100%" />
  </Loader>
);
