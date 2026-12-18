# The screens of templates: tickets TK-446 to TK-449

**Numbers.** The highest ticket number in this repository was TK-445, so these are TK-446 to TK-449. If the ticket vault already uses them, renumber them.

The server of FR-24 is on main: templates, versions, sharing, runs, undo, schedules, saving a work item, cycle or project as a template, and making a new project or list from one. These tickets add what a person sees, as `docs/design.md` 11.14 ("Web") and the patches WT1 to WT6 describe. They are built straight on `main`, one commit each.

| Ticket | What                                                                                                                         | FR                            | Patches  | State   |
| ------ | ---------------------------------------------------------------------------------------------------------------------------- | ----------------------------- | -------- | ------- |
| TK-446 | The page "Templates" in the sidebar's section "More": tabs, search, kind, Duplicate, Hide, Delete                            | FR-24.5                       | WT1      | done    |
| TK-447 | "Save as template" in the menus of a work item, a cycle and a project: what it keeps and leaves out, people as roles, a name | FR-24.6, FR-24.41 to FR-24.45 | WT3      | done    |
| TK-448 | A template's page and editor; "From template" in the New windows                                                             | FR-24.6, FR-24.7 to FR-24.27  | WT2, WT4 | started |
| TK-449 | "Made from" on what a template made, and the section "Repeating work"                                                        | FR-24.46 to FR-24.64          | WT5, WT6 | started |

## TK-446: the page

- `/:workspaceSlug/templates`, listed in `app/(orgdesk)/routes.ts`, built as `orgdesk/templates/templates-list.tsx`.
- The entry shows for everyone who holds `project.items.write` or `org.project.create` anywhere (`orgdesk/templates/may-use.ts`). The section "More" is our own file, so the only change to Plane is the entry's icon (WT1, `helper.tsx`).
- Deleting a template that a schedule uses asks again and then deletes with `?pause_schedules=1`, as the server's `409 used_by_schedule` asks.

## TK-447: Save as template

- One dialog for the whole app, `orgdesk/templates/save-dialog.tsx`, mounted with the other global windows (WT3, `global.tsx`) and opened through `orgdesk.saveAsTemplate`. The menus only add an entry (`useSaveAsTemplateItem`), shown by our permissions: `project.items.write` in the project for a work item or a cycle, `project.manage` for a project or list.
- The dialog asks the server twice before anything is saved, with and without people as variables, so it can say how many people there are and show what each choice leaves out. The name starts as the title, in the field of its language.
- After saving, a toast offers "Open the template", which opens the template's own page.

## TK-448: using a template

- First step, on main: "Use" on a row of the Templates page opens `orgdesk/templates/use-dialog.tsx`, "New from template". It asks for a project (a work item or cycle template) or a place, name and code (a project template), the start date when a date of the template is counted from it, and each variable with the custom fields' inputs. The plan beside it is the server's `preview`, asked 300 ms after a change. "Create" sends the same values with an `Idempotency-Key`, and a run that the server finishes in a job is read again until it ends.
- A date variable whose default is a rule is worked out by `templates/rules/check/` for the start date, until the person picks a date.
- Second step, on main (WT2): the chip "From template" in Plane's New work item window, beside the project chip, for a new work item that is not a sub-item, a copy or a draft. It lists the work item templates one may use, grouped as the design says: this project, its department or folder, the organization, shared with you, yours, examples. With one chosen, Plane's title, description, properties and buttons give way to the same panel as "New from template" (`UseTemplatePanel`), for the project of Plane's chip; removing the chip brings Plane's form back as it was. The template's state is in our window hook (`useNewWork`), so the only change to Plane is the title's condition in `form.tsx`; Plane's empty template state in `provider.tsx` stays as it was.
- Not yet: the list shows the first 50 templates and searches only those; the inside of the focused template beside the list; telling the person when a large run that they closed the window on has finished.
- Third step, on main (WT4): the same chip in the New cycle window, beside the project chip, and in the New project window, under the place of the new project. The windows' content is `OrgdeskTemplateContent`: Plane's own until a template is chosen, then a wider window with the panel, for the project of the window's chip or, for a Project template, starting at the place that opened the window. Unlike the design, Plane's own project fields do not stay above: the panel asks for the place, name and code, as the server's run takes them (no description, cover or lead). Removing the chip brings Plane's form back empty.
- After a run, Plane's lists are read again: the open project's work items, the project's cycles, or the projects and the sidebar's tree (`use-after-run.ts`).
- Fourth step, on main: the template's own page, `/:workspaceSlug/templates/:templateId` (`orgdesk/templates/editor/`). Rows of the Templates page link to it, its menu has "Open", and "New template" makes an empty one of a chosen kind and opens it. On the left, the work items as a numbered outline: title with a button that puts a variable where the cursor is, priority, start and due date as typed rules, each checked by `templates/rules/check/` 300 ms after typing stops and said in words with the date it gives today; a menu adds a sub-item, moves the item in, out, up or down, or deletes it with its sub-items. On the right, the tabs Variables (names in both languages, key, type, default, required, help, options of a choice, currency; a variable in use keeps its key and is not deleted) and Preview (the server's plan of the draft for example values, in a chosen project). Every change is saved as the draft 800 ms later, over the revision the page read; `409 stale_draft` offers "Load their version" or "Keep mine". Publish saves what waits, asks "Publish version n?", and shows each problem at its work item or variable. Versions lists the published ones, each of which can be taken back as the draft. Name and description are a dialog of their own. Who may not change the template reads it, with "Duplicate" and "Use". The editing of the outline is pure and tested (`draft.ts`).
- Not yet in the editor: the date rule's picker in plain words (the rule is typed); a work item's description, state, assignees, labels, estimate, type, custom fields, "only when", dependencies, cycle and modules, which stay as saved and are named under the row; the cycle's own row of a Cycle template and the tabs of a Project template (cycles, modules, states, labels, views, settings); sharing, "Create many" and "Translate"; the read-only view below 768 px.

## TK-449: what a template made, and repeating work

- First step, on main (WT5): one line at the foot of a work item's Properties panel, of a cycle's side panel and of the project's General page, "Made from the template Onboarding, version 3, by Sara Haddad on Tue, Dec 17." (`orgdesk/templates/made-from.tsx`, from `made-from/read/`). The name links to the template's page for who may see it; for others the line names no template. Work made from a draft says so, and a person who left is "someone who has left". Work not made from a template has no line.
