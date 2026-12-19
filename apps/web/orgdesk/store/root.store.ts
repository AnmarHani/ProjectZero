// SPDX-License-Identifier: AGPL-3.0-only

import { registerToastTranslator } from "@plane/blocks/toast";
import { onLanguage, registerCatalogueLoader, registerTextRewrite } from "@plane/i18n";
import type { TLanguage } from "@plane/i18n";
import { withProductName } from "@plane/utils";
import { PeopleAndRolesStore } from "@/orgdesk/access/people-and-roles/people-and-roles.store";
import { AssistantStore } from "@/orgdesk/assistant/assistant.store";
import { FieldValuesStore } from "@/orgdesk/fields/values.store";
import { setDateLanguage } from "@/orgdesk/i18n/dates";
import { setLiteralLanguage, translateLiteral } from "@/orgdesk/i18n/literal";
import { loadOrgdeskCatalogues } from "@/orgdesk/i18n/load";
import { MeetingRowsStore } from "@/orgdesk/meetings/rows.store";
import { FloatingStickies } from "@/orgdesk/stickies/floating.store";
import { SaveAsTemplateStore } from "@/orgdesk/templates/save-as.store";
import type { CoreRootStore } from "@/store/root.store";

/** Our stores, reachable as `orgdesk` on Plane's root store. */
export class OrgdeskRootStore {
  /** The language of the sign-in page. */
  defaultLanguage: TLanguage = "en";
  assistant: AssistantStore;
  fieldValues = new FieldValuesStore();
  meetingRows = new MeetingRowsStore();
  peopleAndRoles = new PeopleAndRolesStore();
  saveAsTemplate = new SaveAsTemplateStore();
  stickies: FloatingStickies;

  constructor(root: CoreRootStore) {
    this.assistant = new AssistantStore(root);
    this.stickies = new FloatingStickies(root);
    registerCatalogueLoader(loadOrgdeskCatalogues);
    onLanguage(setDateLanguage);
    onLanguage(setLiteralLanguage);
    registerTextRewrite((text) => withProductName(text));
    registerToastTranslator(translateLiteral);
  }

  /** The next person sees nothing of the one before. */
  resetOnSignOut() {
    this.fieldValues = new FieldValuesStore();
    this.meetingRows = new MeetingRowsStore();
    this.peopleAndRoles.close();
    this.saveAsTemplate.close();
    this.stickies.reset();
  }
}
