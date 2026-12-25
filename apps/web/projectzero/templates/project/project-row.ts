// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TProject } from "@plane/types";
import type { TRow, TUse } from "../../services/template.service";

type Details = Partial<Pick<TProject, "name" | "identifier" | "description" | "project_lead" | "logo_props">>;
type Overrides = { name: boolean; description: boolean; lead: boolean };

function chosenLogo(logo: TProject["logo_props"] | undefined): TProject["logo_props"] | undefined {
  if (logo?.in_use === "emoji" && logo.emoji?.value) return { in_use: "emoji", emoji: { value: logo.emoji.value } };
  if (logo?.in_use === "icon" && logo.icon?.name && logo.icon.color)
    return { in_use: "icon", icon: { name: logo.icon.name, color: logo.icon.color } };
  return undefined;
}

/** Untouched fields follow the template's variables. A deliberate clear must survive both preview and creation. */
export function projectRow(fields: Details, typed: Overrides, cover?: string): NonNullable<TRow["project"]> {
  const identifier = fields.identifier?.trim().toUpperCase();
  const lead = fields.project_lead;
  const logo = chosenLogo(fields.logo_props);
  return {
    ...(typed.name && fields.name?.trim() && { name: fields.name.trim() }),
    ...(identifier && { identifier }),
    ...(typed.description && { description: fields.description ?? "" }),
    ...(typed.lead && { lead: typeof lead === "string" ? lead : (lead?.id ?? null) }),
    ...(logo && { logo_props: logo }),
    ...(cover && /^https?:\/\//i.test(cover) && { cover_image: cover }),
  };
}

/** The upload belongs to one confirmed run. A preview must never claim an asset. */
export function withCover(body: TUse, asset: string): TUse {
  const [row] = body.rows;
  const project = { ...row.project, cover_image_asset: asset };
  delete project.cover_image;
  return { ...body, rows: [{ ...row, project }] };
}
