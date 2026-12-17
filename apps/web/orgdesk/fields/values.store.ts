// SPDX-License-Identifier: AGPL-3.0-only

import { chunk } from "lodash-es";
import { observable, runInAction } from "mobx";
import type { TAnswerErrors } from "@/orgdesk/components/forms/types";
import { fieldService } from "@/orgdesk/services/field.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TItemValues } from "./types";

type TService = Pick<typeof fieldService, "readValues" | "saveValues">;

/** The rows of one screen ask one by one within this time, and are loaded together. */
const WAIT = 50;
/** The server takes no more at once. */
const MOST = 200;
/** Values that were read longer ago are read again when their item is drawn again. The old ones stay until then. */
const FRESH = 60_000;

/** The custom field values of the work items on the screen. A new person gets a new store. */
export class FieldValuesStore {
  /** As the server gave them. */
  private read = observable.map<string, TItemValues>({}, { deep: false });
  /** Changes that the server has not answered yet, by item. They are shown over the values. */
  private unsaved = observable.map<string, TItemValues>({}, { deep: false });
  private failed = observable.set<string>();

  private wanted = new Set<string>();
  private askedAt = new Map<string, number>();
  private timer?: ReturnType<typeof setTimeout>;
  private saves = new Map<string, Promise<unknown>>();

  constructor(private service: TService = fieldService) {}

  /** Undefined until they are loaded. */
  valuesOf = (itemId: string): TItemValues | undefined => {
    const values = this.read.get(itemId);
    const changes = this.unsaved.get(itemId);
    return changes ? { ...values, ...changes } : values;
  };

  /** True when the last try to load them failed. `want` tries again. */
  couldNotLoad = (itemId: string): boolean => this.failed.has(itemId);

  /** To be called in an effect of an item that is drawn, and for no other item. */
  want = (itemId: string): void => {
    if (Date.now() - (this.askedAt.get(itemId) ?? -Infinity) < FRESH) return;
    this.askedAt.set(itemId, Date.now());
    runInAction(() => this.failed.delete(itemId));
    this.wanted.add(itemId);
    this.timer ??= setTimeout(this.load, WAIT);
  };

  /** The next `want` reads the values of this item again. */
  forget = (itemId: string): void => {
    this.askedAt.delete(itemId);
    runInAction(() => this.read.delete(itemId));
  };

  /**
   * Shows the change at once and saves it. Afterwards the item has what the server answers, or its old values. Gives
   * what is wrong, by field, as codes of `od-fields:error`.
   */
  save = (itemId: string, changes: TItemValues): Promise<TAnswerErrors> => {
    runInAction(() => this.unsaved.set(itemId, { ...this.unsaved.get(itemId), ...changes }));
    // One after the other, so that the last answer is the newest one.
    const saved = (this.saves.get(itemId) ?? Promise.resolve()).then(() => this.send(itemId, changes));
    this.saves.set(itemId, saved);
    return saved;
  };

  private load = async () => {
    this.timer = undefined;
    const ids = [...this.wanted];
    this.wanted.clear();
    await Promise.all(
      chunk(ids, MOST).map(async (some) => {
        try {
          const values = await this.service.readValues(some);
          runInAction(() => {
            for (const id of some) {
              this.read.set(id, values[id] ?? {});
            }
          });
        } catch {
          runInAction(() => {
            for (const id of some) {
              this.askedAt.delete(id);
              this.failed.add(id);
            }
          });
        }
      })
    );
  };

  private send = async (itemId: string, changes: TItemValues): Promise<TAnswerErrors> => {
    let values: TItemValues | undefined;
    let errors: TAnswerErrors = {};
    try {
      values = await this.service.saveValues(itemId, changes);
    } catch (refusal) {
      const { fields } = (refusal as TOdError).details as { fields?: TAnswerErrors };
      errors = fields ?? Object.fromEntries(Object.keys(changes).map((fieldId) => [fieldId, "not_saved"]));
    }
    runInAction(() => {
      if (values) this.read.set(itemId, values);
      const waiting = Object.entries(this.unsaved.get(itemId) ?? {}).filter(
        // A field that was changed again in the meantime waits for its own answer.
        ([fieldId, value]) => changes[fieldId] !== value
      );
      if (waiting.length > 0) this.unsaved.set(itemId, Object.fromEntries(waiting));
      else this.unsaved.delete(itemId);
    });
    return errors;
  };
}
