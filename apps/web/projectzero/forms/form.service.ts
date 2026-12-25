// SPDX-License-Identifier: AGPL-3.0-only

import { isHttpError } from "@plane/services";
import type { TEntry } from "@/projectzero/services/access.service";
import { toBody } from "@/projectzero/services/access.service";
import { PzApiService, toPzError } from "@/projectzero/services/pz-api.service";
import type {
  TAnswer,
  TAnswers,
  TDefinition,
  TExample,
  TFilters,
  TForm,
  TFormRow,
  TItem,
  TSettings,
  TSummary,
} from "./types";

export type TSaved = Pick<TForm, "revision" | "is_changed" | "updated_at" | "look">;
export type TChange = {
  settings?: Partial<TSettings>;
  audience?: TEntry[];
  sharing?: { edit: TEntry[]; read: TEntry[] };
  is_open?: boolean;
  new_address?: boolean;
  results_shown?: boolean;
  owner?: "me";
  reason?: string;
};

const upload = (values: Record<string, string | Blob>) => {
  const data = new FormData();
  for (const [key, value] of Object.entries(values)) data.append(key, value);
  return data;
};

class FormService extends PzApiService {
  list = () =>
    this.call<{ results: TFormRow[]; without_owner: Pick<TFormRow, "id" | "name" | "updated_at">[] }>("get", "/forms/");
  examples = () => this.call<{ results: TExample[]; can_describe: boolean }>("get", "/forms/examples/");
  create = (from: { example?: string; description?: string }) => this.call<TForm>("post", "/forms/", from);
  one = (id: string) => this.call<TForm>("get", `/forms/${id}/`);
  saveDraft = (id: string, draft: TDefinition, revision: number) =>
    this.call<TSaved>("patch", `/forms/${id}/`, { draft, revision });
  change = (id: string, { audience, sharing, ...rest }: TChange) =>
    this.call<TForm>("patch", `/forms/${id}/`, {
      ...rest,
      ...(audience && { audience: toBody(audience) }),
      ...(sharing && { sharing: { edit: toBody(sharing.edit), read: toBody(sharing.read) } }),
    });
  remove = (id: string) => this.call<void>("delete", `/forms/${id}/`);
  copy = (id: string) => this.call<TForm>("post", `/forms/${id}/copy/`);
  publish = (id: string) => this.call<TForm>("post", `/forms/${id}/publish/`);
  invite = (id: string, to: TEntry[], message: string) =>
    this.call<{ told: number }>("post", `/forms/${id}/invite/`, { ...(to.length && { to: toBody(to) }), message });
  remind = (id: string) => this.call<{ told: number; reminded_at: string }>("post", `/forms/${id}/remind/`);
  addPicture = (id: string, file: File) =>
    this.call<{ id: string }>("post", `/forms/${id}/pictures/`, upload({ file }));

  summary = (id: string) => this.call<TSummary>("get", `/forms/${id}/summary/`);
  count = (id: string) => this.call<{ count: number }>("get", `/forms/${id}/count/`);
  answers = (id: string, params: TFilters & { offset?: number }) =>
    this.call<TAnswers>("get", `/forms/${id}/answers/`, undefined, { params });
  answer = (id: string, answerId: string) =>
    this.call<TAnswer & { items: TItem[] }>("get", `/forms/${id}/answers/${answerId}/`);
  removeAnswer = (id: string, answerId: string) => this.call<void>("delete", `/forms/${id}/answers/${answerId}/`);
  removeAnswers = (id: string) => this.call<void>("delete", `/forms/${id}/answers/`);
  exportAnswers = async (id: string, format: "csv" | "xlsx", filters: TFilters) => {
    try {
      const response = await this.request({
        method: "post",
        url: `/api/pz/forms/${id}/answers/export/`,
        data: { ...filters, format },
        responseType: "blob",
      });
      return { blob: response.data as Blob, disposition: String(response.headers["content-disposition"] ?? "") };
    } catch (error) {
      // A refusal comes as a file too.
      if (isHttpError(error) && error.response?.data instanceof Blob)
        error.response.data = JSON.parse(await error.response.data.text());
      throw toPzError(error);
    }
  };

  allowsPublic = () => this.call<{ public_forms: boolean }>("get", "/settings/forms/");
  allowPublic = (isAllowed: boolean) =>
    this.call<{ public_forms: boolean }>("put", "/settings/forms/", { public_forms: isAllowed });
}

export const formService = new FormService();

export const pictureUrl = (formId: string, picture: string) => `/api/pz/forms/${formId}/pictures/${picture}/`;
export const answerFileUrl = (formId: string, file: string) => `/api/pz/forms/${formId}/files/${file}/`;
