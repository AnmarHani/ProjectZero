// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { LabelsList } from "@/projectzero/labels/list";
export function LabelsTab({ departmentId }: { departmentId: string }) {
  return <LabelsList key={departmentId} departmentId={departmentId} />;
}
