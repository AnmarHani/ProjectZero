/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
// local imports
import { MemberFilterSubmenu } from "./member-filter-submenu";

type Props = {
  appliedFilters: string[] | null;
  handleUpdate: (val: string) => void;
  memberIds: string[] | undefined;
};

export const FilterCreatedBy = observer(function FilterCreatedBy(props: Props) {
  const { appliedFilters, handleUpdate, memberIds } = props;
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)

  return (
    <MemberFilterSubmenu
      label={t("common.created_by")} // PROJECTZERO-PATCH(W20)
      memberIds={memberIds}
      appliedFilters={appliedFilters}
      onToggle={handleUpdate}
    />
  );
});
