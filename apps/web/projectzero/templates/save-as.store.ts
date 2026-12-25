// SPDX-License-Identifier: AGPL-3.0-only

import { action, makeObservable, observable } from "mobx";
import type { TTemplateKind } from "@/projectzero/services/template.service";

/** What "Save as template" was chosen on: a work item, a cycle, or a project or list. */
export type TSaveSource = { kind: TTemplateKind; id: string; projectId: string; title: string; returnTo?: HTMLElement };

/** The one dialog "Save as template", opened from the menus of Plane's rows and cards. */
export class SaveAsTemplateStore {
  source: TSaveSource | null = null;

  constructor() {
    makeObservable(this, { source: observable.ref, open: action, close: action });
  }

  open = (source: TSaveSource) => {
    this.source = source;
  };

  close = () => {
    this.source = null;
  };
}
