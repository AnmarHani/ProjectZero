// SPDX-License-Identifier: AGPL-3.0-only

import { makeObservable, observable } from "mobx";

export class BrandStore {
  productName = "OrgDesk";

  constructor() {
    makeObservable(this, { productName: observable });
  }
}
