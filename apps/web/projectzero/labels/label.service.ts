// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { PzApiService } from "@/projectzero/services/pz-api.service";

export type TLabelScope = { kind: "organization" | "department"; id: string | null; label: string };
export type TLabelInput = { name: { en: string; ar: string }; color: string };
export type TSharedLabel = TLabelInput & {
  id: string;
  label: string;
  scope: TLabelScope;
  used: number;
  can: ("change" | "delete")[];
};

const place = (departmentId?: string) => (departmentId ? { department: departmentId } : { organization: true });

class LabelService extends PzApiService {
  list(departmentId?: string) {
    return this.call<TSharedLabel[]>("get", "/labels/", undefined, {
      params: { place: JSON.stringify(place(departmentId)) },
    });
  }

  create(departmentId: string | undefined, values: TLabelInput) {
    return this.call<TSharedLabel>("post", "/labels/", { ...values, place: place(departmentId) });
  }

  edit(id: string, values: TLabelInput) {
    return this.call<TSharedLabel>("patch", `/labels/${id}/`, values);
  }

  remove(id: string, force: boolean) {
    return this.call<void>("delete", `/labels/${id}/`, undefined, force ? { params: { force: 1 } } : {});
  }
}

export const labelService = new LabelService();
