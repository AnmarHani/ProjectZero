// SPDX-License-Identifier: AGPL-3.0-only

import type { TLevel } from "@/projectzero/tokens/types";

/** The parts of OpenAPI 3.1 that our reference uses. A text in Arabic stands beside the English one as `x-…-ar`. */
export type TSchema = {
  $ref?: string;
  type?: string | string[];
  format?: string;
  enum?: (string | number)[];
  default?: unknown;
  minimum?: number;
  maximum?: number;
  maxLength?: number;
  minItems?: number;
  maxItems?: number;
  pattern?: string;
  properties?: Record<string, TSchema>;
  required?: string[];
  items?: TSchema;
  additionalProperties?: TSchema | boolean;
  anyOf?: TSchema[];
};

export type TParameter = {
  name: string;
  in: "path" | "query" | "header";
  required?: boolean;
  description?: string;
  "x-description-ar"?: string;
  schema: TSchema;
};
type TRef = { $ref: string };

export type TContent = Record<string, { schema?: TSchema; example?: unknown }>;
export type TAnswer = { content?: TContent };

export type TRawOperation = {
  operationId: string;
  summary: string;
  "x-summary-ar": string;
  description?: string;
  "x-description-ar"?: string;
  tags: string[];
  "x-areas": Record<string, TLevel>;
  /** Whether a token that is limited to chosen places opens it. */
  "x-limited": boolean;
  parameters?: (TParameter | TRef)[];
  requestBody?: { required?: boolean; content: TContent };
  responses: Record<string, TAnswer | TRef>;
};

export type TTag = { name: string; "x-name": string; "x-name-ar": string };

export type TDocument = {
  info: { description: string; "x-description-ar": string };
  tags: TTag[];
  paths: Record<string, Partial<Record<TLowerMethod, TRawOperation>>>;
  components: { schemas: Record<string, TSchema>; parameters: Record<string, TParameter> };
};

type TLowerMethod = "get" | "post" | "put" | "patch" | "delete";
export type TMethod = Uppercase<TLowerMethod>;

/** One address with one method, with everything that it refers to put in its place, except shapes of data. */
export type TOperation = Omit<TRawOperation, "parameters" | "responses" | "requestBody"> & {
  id: string;
  method: TMethod;
  /** Behind `/api/v1`, with the names of IDs in braces. */
  path: string;
  parameters: TParameter[];
  body?: { type: string; isRequired: boolean; schema: TSchema; example?: unknown };
  /** What a call that worked can answer. */
  answers: { status: string; type?: string; schema?: TSchema }[];
};

export type TLanguage = "en" | "ar";
