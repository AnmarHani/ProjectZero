// SPDX-License-Identifier: AGPL-3.0-only

import { observable, runInAction } from "mobx";
import { registerToastTranslator } from "@plane/blocks/toast";
import { onLanguage, onLiteral, registerCatalogueLoader, registerTextRewrite } from "@plane/i18n";
import type { TLanguage } from "@plane/i18n";
import { withProductName } from "@plane/utils";
import { PeopleAndRolesStore } from "@/projectzero/access/people-and-roles/people-and-roles.store";
import { AssistantStore } from "@/projectzero/assistant/assistant.store";
import { FieldValuesStore } from "@/projectzero/fields/values.store";
import { HelpStore } from "@/projectzero/help/help.store";
import { setDateLanguage } from "@/projectzero/i18n/dates";
import { translateLiteral } from "@/projectzero/i18n/literal";
import { loadProjectZeroCatalogues } from "@/projectzero/i18n/load";
import { MeetingRowsStore } from "@/projectzero/meetings/rows.store";
import { FloatingStickies } from "@/projectzero/stickies/floating.store";
import { templateService } from "@/projectzero/services/template.service";
import { MadeFromStore } from "@/projectzero/templates/made-from/made-from.store";
import { TemplateRunsStore } from "@/projectzero/templates/use/run.store";
import { SaveAsTemplateStore } from "@/projectzero/templates/save-as.store";
import type { CoreRootStore } from "@/store/root.store";

/** Our stores, reachable as `projectzero` on Plane's root store. */
export class ProjectZeroRootStore {
  /** The language of the sign-in page. */
  defaultLanguage: TLanguage = "en";
  assistant: AssistantStore;
  help = new HelpStore();
  fieldValues = new FieldValuesStore();
  meetingRows = new MeetingRowsStore();
  peopleAndRoles = new PeopleAndRolesStore();
  madeFrom = new MadeFromStore(templateService.madeFrom);
  templateRuns = new TemplateRunsStore(templateService.runOf);
  saveAsTemplate = new SaveAsTemplateStore();
  stickies: FloatingStickies;

  constructor(root: CoreRootStore) {
    this.assistant = new AssistantStore(root);
    this.stickies = new FloatingStickies(root);
    registerCatalogueLoader(loadProjectZeroCatalogues);
    onLanguage(setDateLanguage);
    // Whoever shows a text of the code is drawn again in another language.
    const language = observable.box("");
    onLiteral(() => language.get());
    onLanguage((next) => runInAction(() => language.set(next)));
    registerTextRewrite((text) => withProductName(text));
    registerToastTranslator(translateLiteral);
  }

  /** The next person sees nothing of the one before. */
  resetOnSignOut() {
    this.help.close();
    this.fieldValues = new FieldValuesStore();
    this.meetingRows = new MeetingRowsStore();
    this.peopleAndRoles.close();
    this.madeFrom.reset();
    this.templateRuns.reset();
    this.saveAsTemplate.close();
    this.stickies.reset();
  }
}
