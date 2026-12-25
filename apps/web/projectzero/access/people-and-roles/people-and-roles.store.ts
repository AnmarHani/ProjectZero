// SPDX-License-Identifier: AGPL-3.0-only

import { action, makeObservable, observable } from "mobx";
import type { TPlaceTarget } from "./helpers";

/** The single "People and roles" window opened from the sidebar tree or a parent link. */
export class PeopleAndRolesStore {
  target: TPlaceTarget | null = null;

  constructor() {
    makeObservable(this, { target: observable.ref, open: action, close: action });
  }

  open = (target: TPlaceTarget) => {
    this.target = target;
  };

  close = () => {
    this.target = null;
  };
}
