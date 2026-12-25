// SPDX-License-Identifier: AGPL-3.0-only

import { observable, runInAction } from "mobx";
import type { IUserLite } from "@plane/types";
import { automation } from "./automation";

const known = observable.map<string, IUserLite>({}, { deep: false });

/** A program with an account of its own. It is no member, so no list of people has it, but it can have written what a
 *  person reads. Those that were deleted keep their name. */
export const serviceAccount = (id: string): IUserLite | undefined => known.get(id);

export const serviceAccounts = (): IUserLite[] => [...known.values()];

export const keepServiceAccounts = (accounts: IUserLite[]) =>
  runInAction(() => known.replace(accounts.map((account) => [account.id, account])));

/** Where people are chosen to look for what they created: automations and service accounts create too. */
export const withPrograms = (people: IUserLite[], accounts: IUserLite[]): IUserLite[] => [
  ...people,
  automation(),
  ...accounts,
];

export const programOptions = (accounts: IUserLite[]) =>
  withPrograms([], accounts).map(({ id, display_name: label }) => ({ id, label }));
