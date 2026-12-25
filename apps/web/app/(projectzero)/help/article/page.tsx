// SPDX-License-Identifier: AGPL-3.0-only

import { HelpArticlePage } from "@/projectzero/help/help-center";
import type { Route } from "./+types/page";

export default function ArticlePage({ params: { workspaceSlug, article } }: Route.ComponentProps) {
  return <HelpArticlePage slug={workspaceSlug} article={article} />;
}
