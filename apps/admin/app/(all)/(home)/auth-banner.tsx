/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane constants
import type { TAdminAuthErrorInfo } from "@plane/constants";
import { Banner } from "@makeplane/propel/components/banner";

type TAuthBanner = {
  bannerData: TAdminAuthErrorInfo | undefined;
  handleBannerData?: (bannerData: TAdminAuthErrorInfo | undefined) => void;
};

export function AuthBanner(props: TAuthBanner) {
  const { bannerData, handleBannerData } = props;

  if (!bannerData) return <></>;
  return (
    <Banner
      placement="inline"
      variant="info"
      role="alert" // PROJECTZERO-PATCH(A3): read out, as on the web app's sign-in page
      description={<>{bannerData.message}</>}
      dismissLabel="Dismiss banner"
      onDismiss={() => handleBannerData && handleBannerData(undefined)}
    />
  );
}
