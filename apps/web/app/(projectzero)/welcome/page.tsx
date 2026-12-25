// SPDX-License-Identifier: AGPL-3.0-only

import { useRouter } from "next/navigation";
import { Welcome } from "@/projectzero/welcome/welcome";
import type { Route } from "./+types/page";

/** The tour of a new person, for whoever wants to see it again. */
export default function WelcomePage({ params: { workspaceSlug } }: Route.ComponentProps) {
  const router = useRouter();
  return <Welcome onDone={() => router.push(`/${workspaceSlug}/`)} />;
}
