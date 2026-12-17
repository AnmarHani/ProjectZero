// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

/** A line of a list of people: "everyone", a person, a group or a department. */
export type TEntry = { kind: "everyone" | "person" | "group" | "department"; id?: string | null; label: string };
export type TEntryKind = TEntry["kind"];

/** A group or a department with the IDs of its active members. */
export type TAudienceOption = TEntry & { kind: "group" | "department"; id: string; members: string[] };

/** As the server takes it: "everyone" has no ID, and nobody sends a label. */
export const toBody = (entries: TEntry[]): Pick<TEntry, "kind" | "id">[] =>
  entries.map(({ kind, id }) => (id ? { kind, id } : { kind }));

class AccessService extends OdApiService {
  audienceOptions = () =>
    this.call<{ results: TAudienceOption[] }>("get", "/audience-options/").then(({ results }) => results);
}

export const accessService = new AccessService();
