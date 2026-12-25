// SPDX-License-Identifier: AGPL-3.0-only

import { redirect } from "react-router";
import type { ClientLoaderFunctionArgs } from "react-router";

/** The settings page "Meetings" of earlier versions, which older notices still open. */
export const clientLoader = ({ params }: ClientLoaderFunctionArgs) => {
  throw redirect(`/${params.workspaceSlug}/settings/connected-apps/calendly/`);
};

export default function MovedMeetingsSettings() {
  return null;
}
