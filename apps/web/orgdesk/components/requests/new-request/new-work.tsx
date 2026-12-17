// SPDX-License-Identifier: AGPL-3.0-only

import { DialogActions, DialogMain } from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { LeaveButton } from "./leave";
import { PersonalTaskBody } from "./personal-task-body";
import { OrgdeskRequestFormBody } from "./request-form-body";
import { NewWorkContext } from "./use-new-work";
import type { TNewWork } from "./use-new-work";

/** The lower part of Plane's window, in place of Plane's, when it makes something other than a work item. */
export function OrgdeskNewWork({ work }: { work: TNewWork }) {
  const { t } = useTranslation();
  const { choice, close } = work;

  const body = () => {
    if (choice.kind === "request") {
      const { typeId, requestId } = choice;
      return <OrgdeskRequestFormBody key={requestId ?? typeId} typeId={typeId} requestId={requestId} onDone={close} />;
    }
    if (choice.kind === "personal") return <PersonalTaskBody onDone={close} />;
    return (
      <>
        <DialogMain>
          <p className="min-h-32 text-body-xs-regular text-tertiary">{t("od-new-request:start")}</p>
        </DialogMain>
        <DialogActions>
          <LeaveButton isChanged={false} />
        </DialogActions>
      </>
    );
  };

  return <NewWorkContext.Provider value={work}>{body()}</NewWorkContext.Provider>;
}
