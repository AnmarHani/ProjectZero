// SPDX-License-Identifier: AGPL-3.0-only

import { FormPage } from "@/projectzero/forms/form-page";
import type { Route } from "./+types/page";

export default function OneFormPage({ params }: Route.ComponentProps) {
  return <FormPage key={params.formId} {...params} />;
}
