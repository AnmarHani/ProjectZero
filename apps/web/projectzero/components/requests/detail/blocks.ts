// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import { RequestRoute } from "../route/route-block";
import type { TRequestDetail } from "../types";
import { ProjectZeroCommentsBlock } from "../comments/comments-block";
import { RequestFiles } from "../files/request-files";
import { RequestTasks } from "../tasks/request-tasks";
import { RequestAnswers } from "./answers";
import { RequestProperties, RequestPropertyRow, RequestTitle } from "./properties";

export type TRequestColumn = "main" | "aside";

type TRequestBlock = {
  key: string;
  /** `column` is one of the two columns of the page. Without it, everything stands in one. */
  Component: ComponentType<{ request: TRequestDetail; column?: TRequestColumn }>;
  /** On the page of a request it stands in the side column. */
  isAside?: boolean;
};

/** What the panel and the page of a request show, from top to bottom. */
export const REQUEST_BLOCKS: TRequestBlock[] = [
  { key: "title", Component: RequestTitle },
  { key: "property-row", Component: RequestPropertyRow },
  { key: "route", Component: RequestRoute },
  { key: "answers", Component: RequestAnswers },
  { key: "files", Component: RequestFiles },
  { key: "tasks", Component: RequestTasks },
  { key: "properties", Component: RequestProperties, isAside: true },
  { key: "comments", Component: ProjectZeroCommentsBlock },
];
