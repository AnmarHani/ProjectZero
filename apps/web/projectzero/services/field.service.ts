// SPDX-License-Identifier: AGPL-3.0-only

import { asSent } from "@/projectzero/fields/types";
import type { TField, TFieldChange, TItemValues } from "@/projectzero/fields/types";
import type { TPlace } from "./access.service";
import { PzApiService } from "./pz-api.service";

export type TFieldList = { results: TField[]; can_manage: { organization: boolean; here: boolean } };

const withDefault = <T extends Partial<TFieldChange>>(change: T) =>
  change.default === undefined ? change : { ...change, default: asSent(change.default) };

class FieldService extends PzApiService {
  /** The fields a person sees at a place. With `manage`, all definitions that they may change there, hidden ones too. */
  list = (place: TPlace, manage = false) =>
    this.call<TFieldList>("get", "/fields/", undefined, {
      params: { place: JSON.stringify(place), ...(manage ? { manage: 1 } : {}) },
    });
  create = (scope: TPlace, values: TFieldChange) =>
    this.call<TField>("post", "/fields/", { scope, ...withDefault(values) });
  update = (id: string, change: Partial<TFieldChange>) =>
    this.call<TField>("patch", `/fields/${id}/`, withDefault(change));
  /** Without `confirm`, a field that has values is refused with `field_has_values` and their number. */
  remove = (id: string, confirm = false) =>
    this.call<TField>("delete", `/fields/${id}/`, undefined, { params: confirm ? { confirm: 1 } : {} });
  restore = (id: string) => this.call<TField>("post", `/fields/${id}/restore/`);

  /** An item that the reader cannot open is not in the answer. */
  readValues = (ids: string[]) =>
    this.call<{ values: Record<string, TItemValues> }>("post", "/items/values/read/", { ids }).then(
      ({ values }) => values
    );
  /** Gives back all values of the item after the save. */
  saveValues = (itemId: string, changes: TItemValues, aiAssisted = false) =>
    this.call<{ values: TItemValues }>(
      "put",
      `/items/${itemId}/values/`,
      Object.fromEntries(Object.entries(changes).map(([fieldId, value]) => [fieldId, asSent(value)])),
      aiAssisted ? { headers: { "X-PZ-AI-Assisted": "1" } } : {}
    ).then(({ values }) => values);
}

export const fieldService = new FieldService();
