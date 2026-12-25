// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ComponentProps } from "react";
import { goalRatio } from "../widget-data";
import { ProgressBody } from "./progress";

/** The API caps the bar at one. The share here is the true one, also of a goal that was exceeded. */
export const GoalBody = (props: Omit<ComponentProps<typeof ProgressBody>, "share">) => (
  <ProgressBody {...props} share={goalRatio(props.series.total.m0, props.spec.target)} />
);
