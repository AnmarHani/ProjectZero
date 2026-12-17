// SPDX-License-Identifier: AGPL-3.0-only

import type { TRequestReaders } from "../types";

// Stands in until the New request window brings the real one (TK-110).
export function OrgdeskWhoCanRead({ readers }: { readers: TRequestReaders }) {
  return (
    <ul className="flex flex-col gap-2 text-body-xs-regular text-primary">
      {readers.groups.map(({ kind, items }) => (
        <li key={kind}>
          <bdi>{items.map(({ label }) => label).join(", ")}</bdi>
        </li>
      ))}
    </ul>
  );
}
