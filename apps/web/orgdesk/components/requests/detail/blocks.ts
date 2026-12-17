// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import type { TRequestDetail } from "../types";
import { RequestAnswers } from "./answers";
import { RequestProperties, RequestPropertyRow, RequestTitle } from "./properties";

type TRequestBlock = {
  key: string;
  Component: ComponentType<{ request: TRequestDetail }>;
  /** On the page of a request it stands in the side column. */
  isAside?: boolean;
};

/** What the panel and the page of a request show, from top to bottom. */
export const REQUEST_BLOCKS: TRequestBlock[] = [
  { key: "title", Component: RequestTitle },
  { key: "property-row", Component: RequestPropertyRow },
  { key: "answers", Component: RequestAnswers },
  { key: "properties", Component: RequestProperties, isAside: true },
];
