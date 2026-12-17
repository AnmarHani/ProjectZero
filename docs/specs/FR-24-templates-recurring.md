---
name: fr-24-templates-recurring
description: "Templates for work items, cycles and projects, with variables and worked-out dates, many at once, and recurring work"
project: ClickUp
type: spec
status: validated-auto
priority: should
requires: [FR-03, FR-04, FR-06, FR-07, FR-08, FR-09, FR-19]
---

# FR-24: Templates and recurring work

**Story:** As a person who starts the same kind of work again and again, I want to build it once as a template, fill in what differs each time, and get the finished work items with the right people and dates, so that I do not rebuild the same thing and nothing is forgotten.

**The rule in one sentence:** a template is a plan with blanks; using it fills the blanks, shows exactly what will be created, and creates it as the person who pressed the button, with the rights that person has and no others.

Rewritten on 2026-12-17 for SRS 2.1 (first written as 1.7; adapted to the structure of SRS 2.0, see "Adapted to the structure" below), at the owner's request. FR-24.1 to FR-24.3 keep their numbers and their meaning; everything from FR-24.4 on is new. `docs/design.md` section 11.14 says how it is built, `docs/design-ui.md` section 8.25 how it looks, and `docs/mockups/templates.html` shows it.

## Words

| Word | Meaning |
|---|---|
| Template | A saved plan of one of three kinds: Work item, Cycle or Project |
| Variable | A blank in a template that is filled in each time the template is used, such as "Employee" or "Launch date" |
| Date rule | How one date of a template is worked out, such as "3 working days before Launch date" |
| Run | One press of "Create": one thing or many things made from one template |
| Schedule | A rule that uses a template by itself, for recurring work |

## Adapted to the structure

SRS 2.0 put everything into one tree of places with one access rule (FR-36, FR-04). For templates this means:

- **FR-24.66** A Project template shall make a project or a list, in the place the person chooses. The parts of a template that a list cannot hold (cycles, modules) shall be left out, and the preview shall say so. A Cycle template shall not be offered in a list.
- **FR-24.67** A project or list made from a template shall use a status set (FR-37.5): the set the template names if the chosen place offers it, else the standard set of that place. Using a template shall never add a status to a shared set.
- **FR-24.68** A work item in a template shall be able to name a team (FR-38). The team shall be used only where it can do the work in the target, and otherwise be left out with a line in the preview.
- **FR-24.69** A schedule shall be able to create its work in a project or in a list.

Words that changed: groups are teams, the role Member is Editor, and the sidebar's Workspace section is "More".

## Acceptance criteria

**Kept from version 1.0**

- **FR-24.1** The system shall let a person save a project as a template with its states, labels, modules, cycles, work items with their sub-items, custom fields, dependencies and views, and with its dashboards once dashboards exist (FR-20), and without its comments, files, links, history and people.
- **FR-24.2** WHEN something is created from a template, the system shall work out every date from the new start date, from the values filled in and from the other dates it depends on.
- **FR-24.3** The system shall create work from a template on a daily, weekly, monthly or yearly schedule, or a set number of days after the last one is finished.

**Templates and where they are found**

- **FR-24.4** The system shall provide templates of three kinds: Work item (one work item with its sub-items, up to five levels deep), Cycle (one cycle with its work items) and Project (FR-24.1).
- **FR-24.5** The system shall provide one page "Templates", reached from the sidebar, that lists every template the person may use, with search by name in both languages, filters by kind and by origin (yours, shared with you, examples), grouping by kind, by who it is shared with or by owner, and sorting by last use, name or number of uses. There shall be no second list of templates anywhere else.
- **FR-24.6** The system shall offer "From template" in Plane's New work item, New cycle and New project windows, and "Save as template" on a work item, a cycle and a project.
- **FR-24.7** Before a template is chosen, the page and the picker shall show what is inside it: its work items as an outline, its variables, how its dates are worked out, and how many things it creates.
- **FR-24.8** A template shall have a name and a description in English and in Arabic; one of the two is enough (FR-07.7). The titles and descriptions of the work inside a template have one text (FR-07.8).
- **FR-24.9** For each work item a template shall hold its title, description, work item type, state, priority, assignees, labels, start date, due date, estimate, the values of the custom fields of its type, its place among the sub-items, and its dependencies on other work items of the same template with their kind and delay. A Cycle template adds the cycle's name, description, start and end. A Project template adds what FR-24.1 names, the project's feature switches and its estimate scale.
- **FR-24.10** The template editor shall show the work as Plane shows it, as a list with sub-items and property chips, with a preview beside it that uses example values and can be read as a list or as a timeline.
- **FR-24.11** A work item of a template may carry one condition on a yes or no variable or on a choice variable. WHEN the condition is not met, the system shall create neither that work item nor its sub-items.
- **FR-24.12** The system shall let a person duplicate any template they may use. The copy is private and theirs.

**Variables**

- **FR-24.13** A template shall declare up to 40 variables of the types text, long text, number, money, date, person, choice (one of a list) and yes or no. Each variable has a name in both languages, help text, an optional default and a "required" switch.
- **FR-24.14** A variable shall be usable inside titles and descriptions, and as the value of an assignee, a project or module lead, a date, a label, a priority and a custom field of a fitting type. One variable may be used in any number of places, and every place gets the same value.
- **FR-24.15** WHEN the author types `{{` in a title or a description, the editor shall offer the template's variables and insert the chosen one as a chip.
- **FR-24.16** IF a required variable is empty or a value does not fit its type, THEN the system shall refuse to create, and shall name the variable and say what is expected.
- **FR-24.17** WHEN an optional variable is empty, the system shall put nothing in its place in a text, assign nobody, set no label, and leave empty every date that depends on it. The preview shall say so.
- **FR-24.18** Renaming a variable shall change nothing where it is used. IF a variable that is in use is deleted, THEN the editor shall refuse and list the places.

**Dates**

- **FR-24.19** Every date in a template shall be empty, a fixed date, or worked out from one of: the day of creating, the start date of what is created, a date variable, or the start or due date of another work item or cycle of the same template; plus or minus a number of days, weeks, months, years or working days.
- **FR-24.20** The system shall offer two ways to write the same date rule: a picker in plain words ("3 working days before Launch date") and a typed form (`TODAY - 10`, `{{launch}} - 2 weeks`). Both shall store the same thing, and the editor shall show a typed rule as a sentence too.
- **FR-24.21** The typed form shall be read by the system's own formula parser with its fixed list of functions (FR-19.7, NFR-05).
- **FR-24.22** Working days, holidays and the first day of the week shall come from the organization's settings, which holders of `org.settings.manage` change.
- **FR-24.23** WHEN months or years are added to a day that the resulting month does not have, the system shall take that month's last day.
- **FR-24.24** A date rule may say what happens when its result is not a working day: keep it, take the next working day, or take the working day before.
- **FR-24.25** IF date rules depend on each other in a circle, THEN the system shall refuse to publish the template and name them. IF a start date falls after its due date for the values given, THEN the preview shall say so and the system shall refuse to create that one.
- **FR-24.26** "The day of creating" shall be the day in the organization's time zone.

**Using a template once**

- **FR-24.27** Before anything is created, the system shall always offer a preview with the real titles, people and dates, and with everything that will be left out and why. A preview shall save nothing.
- **FR-24.28** A person who may create something without a template may create it with one, and never more. Every created thing shall pass the same checks as if that person had made it by hand: the right to add to the project, who can be assigned there, required fields, and the restrictions of custom fields (FR-04, FR-08.3, NFR-03).
- **FR-24.29** WHEN a work item template is used in a project, the system shall match work item types, states and labels by name. A state the project does not have becomes the project's default state of the same group, among the six groups of FR-37.1. A label the project does not have is created only if the person may create labels there and agrees in the preview; otherwise it is left out. A person named in the template who cannot be assigned in the project is left out. The preview shall list each of these.
- **FR-24.30** Each thing created from a template shall be created completely or not at all.
- **FR-24.31** Pressing "Create" twice shall not create twice.
- **FR-24.32** WHEN creating has finished, the system shall show a link to everything it made at the top level.
- **FR-24.33** The system shall send each person one notice for all the work items a run assigned to them, in place of one notice per work item.

**Many at once**

- **FR-24.34** The system shall let a person create several things from one template in a table: one row for each thing and one column for the start date and for each variable. A run holds at most 100 rows for a Work item template, 50 for a Cycle template and 20 for a Project template, and creates at most 5,000 work items.
- **FR-24.35** The table shall accept cells pasted from a spreadsheet, adding rows as needed, and shall let a value be filled down a column.
- **FR-24.36** The system shall check every cell and show a problem at its cell, in words. A person is given by email address or by exact name, a date in the forms the person's language uses, and a choice by its name in either language.
- **FR-24.37** The table shall show, for each row, the name and the first and last date of what will be created, and the full preview of the row in focus.
- **FR-24.38** One press shall create all rows in the background. The system shall show how many are done and which failed, shall let the person leave the page, and shall tell them when it has finished.
- **FR-24.39** A row that fails shall not stop the other rows. Failed rows shall be correctable and creatable again without creating the others a second time.
- **FR-24.40** For 24 hours the person who started a run shall be able to take back exactly what that run made. Anything that somebody has changed since stays, together with everything of its row, and the result shall name what stayed and why. The dialog shall say beforehand that notices already sent are not taken back.

**Saving something as a template**

- **FR-24.41** Saving as a template shall need the right to change the thing: adding work items in the project for a work item or a cycle, and managing the project for a project.
- **FR-24.42** A saved template shall hold only what the person saving can see, and never: comments, files, links, history, followers, reactions and logged time; people by name, whether assignees, leads, members, mentions or values of person fields; values of custom fields that are restricted by role (FR-08.3), and of file and relation fields; relations to work items that are not saved with it; pictures and embedded work items in descriptions; item numbers; clients, budgets and rates.
- **FR-24.43** The system shall let the person saving turn each person it leaves out into a person variable.
- **FR-24.44** Dates shall be saved as distances from the earliest start date among the things saved.
- **FR-24.45** Before saving, the dialog shall list what is copied and what is not, with counts. A new template is private.
- **FR-24.46** The author may set a person by name on purpose in the editor. The editor shall then say that everyone who may use the template sees that name.

**Sharing and rights**

- **FR-24.47** The owner shall be able to share a template with people, teams, departments or everyone, chosen with the audience picker (FR-03.5), and with a place: a project or list the owner may add work items to, a department or folder where the owner is Maintainer or Manager, or, for an org admin, the organization. A template shared with a place shall be offered in every project and list inside it (FR-37.8).
- **FR-24.48** Sharing a template shall give the right to read and use the template and nothing else. It shall give no access to any project or work item.
- **FR-24.49** A template shall be changed and deleted by its owner, and a template shared with a project also by that project's managers. Everybody else duplicates it.
- **FR-24.50** IF a person may not see a template, THEN the system shall not reveal it in lists, pickers, search, counts or links, and its address shall answer as one that does not exist (FR-04.13).
- **FR-24.51** WHEN a template that was saved from a project is shared with somebody who cannot open that project, the system shall tell the project's managers who shared it, with whom, and how many work items it holds.
- **FR-24.52** The values a person fills in when using a template shall be readable only by that person, apart from what they become in the created work.
- **FR-24.53** The system shall record in the audit log, with IDs only: sharing and its changes, saving from a work item, cycle or project, each run with its count, taking a run back, and every change of a schedule. It shall record nothing about the content of a private template.
- **FR-24.54** WHEN the owner of a shared template is deactivated, the template shall stay usable. Holders of `org.settings.manage` shall be able to give it to another person or delete it, without opening it.

**Versions and trace**

- **FR-24.55** Changes to a template shall be kept as a draft until the author publishes them. Each publishing makes a numbered version. Using a template always takes the newest published version.
- **FR-24.56** Changing or deleting a template shall change nothing that was made from it.
- **FR-24.57** The system shall keep, for everything made from a template, which template and which version it came from, who made it and when, and shall show this on the work item, the cycle and the project. The template's name is shown only to people who may see the template.
- **FR-24.58** The author shall be able to read earlier versions and take one back as the draft.

**Recurring work**

- **FR-24.59** A schedule shall name a template, a project for a Work item or Cycle template, how often (FR-24.3), how many days before its start each one is created, and for each variable a fixed value or a rule that is worked out from the start date.
- **FR-24.60** A schedule shall create with the rights its owner has at that moment. IF the owner is deactivated or may no longer create there, THEN the schedule shall pause, and the owner and the project's managers shall be told.
- **FR-24.61** A schedule shall create at most once for each occurrence. IF the server was down at the planned time, THEN the latest missed occurrence shall be created once afterwards.
- **FR-24.62** The system shall let a person make a work item repeat in one step from the work item itself. This saves the work item as a private template and makes a schedule for it.
- **FR-24.63** IF a schedule fails three times in a row, THEN the system shall pause it and tell its owner.
- **FR-24.64** Schedules shall be listed on the Templates page, and those of one project on that project's Automations page.

**Examples and requests**

- **FR-24.65** The system shall come with five example templates, each in English and in Arabic: onboarding a new employee, a monthly closing, a software release, a client project and an event. An example is used and duplicated like any template. Holders of `org.settings.manage` shall be able to hide each one.
- **FR-24.66** There shall be no template for a request: a request type is its form. WHERE automation rules exist (FR-17), a rule shall be able to create work from a template in a project where the rule's author may add work items. It shall pass on the request's number and dates, and no text from the request (FR-17.4).

## Edge cases

- 31 January plus one month is 28 February, or 29 February in a leap year. Plus one month and then one more month is 28 March; plus two months is 31 March. The editor shows this for the example values.
- 29 February plus one year is 28 February.
- "3 working days before" a Sunday, with Sunday to Thursday as working days, is the Tuesday before. A holiday in between moves it one working day further back.
- A date variable that is empty and not required: every date that depends on it is empty, and so is every date that depends on those.
- A worked-out date before 1 January 2000 or after 31 December 2100 is refused as a mistake.
- A title that is longer than 255 characters after the variables are filled in is refused at its cell. It is never cut.
- A template is used in a project that has no cycles or modules switched on: the work items are created without them, and the preview says so.
- A cycle from a template would overlap another cycle of the project: refused, with the name of the other cycle, as Plane refuses it by hand.
- A project code that is taken: refused at its cell before anything is created.
- A custom field of the template does not exist in the target project: its value is left out and the preview says so. A required custom field of the target type without a value: refused, with the field's name.
- A person chosen for a new project from a template is not yet a member: the preview says that they will be given the Editor role, and adding them passes the same check as adding a member by hand (FR-04.14).
- A dependency whose other end is skipped by a condition is not created.
- Two people have the same name in a pasted cell: the cell asks for the email address.
- The template gets a new version while a table is open: the run uses the version the table was opened with, and the table says that a newer one exists.
- The template is deleted while a run is in progress: the run finishes with the version it started with.
- The person loses the right to add to the project while a run is in progress: the rows not yet created fail with that reason; the created ones stay.
- Taking back a run that created a project deletes that project, if nobody but its creator has changed anything in it.
- A label that a run created in an existing project stays when the run is taken back, because other work may use it by then.
- A schedule "on the 31st" creates on the last day of shorter months.
- A schedule "5 days after the last one is finished" counts from the day its top work item reaches a completed or cancelled state. Reopening it does not create a second one.
- A template that a schedule uses is deleted: the schedule pauses and its owner is told.
- A private template is never shown to org admins, and emergency access does not apply to templates.

## Not in this version

- Templates for personal tasks, pages, modules on their own, and requests.
- Files attached to a template. A description may hold links.
- Several people in one variable, and conditions with more than one part.
- Filling Plane's own New work item form from a template, to change the work item before it is saved. The work item is created and opens for editing.
- Changing what was already made when its template changes.
- A template that includes another template.
- Folders or tags for templates, and marking a template as recommended.
- Writing templates to a file and reading them from one. The stored form carries a version number so that this can be added.
- Approval before a template is shared with everyone.
- A template drafted by AI. The AI assistant (FR-34) may propose one later.

## Decisions made for you

| # | Decision | Why |
|---|---|---|
| D-1 | "Templates" is one entry in the sidebar's section "More", for everyone who may create work items or projects. The list of templates in project settings is dropped | One place. A second list would repeat it (NFR-15) |
| D-2 | Three kinds: Work item, Cycle, Project. A module is saved with its project | These are the three things Plane has a "New" window for, so "From template" has a home |
| D-3 | Eight variable types; a person variable holds one person | They cover the examples. Two designers are two variables with two names, which reads better in a table |
| D-4 | Changes are a draft until published, and versions are numbered | A half-changed template is never used, and the trace of FR-24.57 has something to point at |
| D-5 | Anyone may share their template with any audience. Nobody approves it | It is the same rule as for shared views (FR-10.3). A template gives no access and holds its author's own text |
| D-6 | People are never saved by name. The person saving may turn them into variables | "Who worked on what" must not travel to people outside the project. A name set on purpose in the editor is the author's choice |
| D-7 | Values of role-restricted custom fields are never saved, also not on request | A template's readers are chosen by audience, a field's readers by role; the two cannot be compared safely |
| D-8 | Saving a project as a template needs the right to manage it, and its managers are told when the template leaves the project | One press copies every title of a project. That is more than a member does by hand |
| D-9 | Taking back a run is offered for 24 hours, to the person who started it, and leaves whatever somebody touched | It removes by the list of what the run made and never by a search, through the same delete as by hand. The same window as "Undo import" (FR-28) |
| D-10 | Until an org admin sets it, the working week is Sunday to Thursday and the week starts on Sunday | Working days need a start value. A-05 says nothing is assumed, so the Templates page asks an org admin to confirm it once |
| D-11 | One notice per person per run | Thirty notices for thirty tasks of one onboarding would bury everything else |
| D-12 | A missing label is created only with the right and a tick; a missing state becomes the default of its group; a person who cannot be assigned is left out | A template must stay usable in a project that is set up differently, and must never do more than its user may |
| D-13 | The texts inside a template have one language. Each example ships as an English and an Arabic template | A template's task titles become titles of work (FR-07.8) |
| D-14 | A schedule runs as its owner | The same rule as automation rules (FR-17.4): no work appears that nobody is answerable for |
| D-15 | Work item and Cycle templates, with many at once, move to M2. Project templates and schedules stay in M5 | They need nothing from M3 or M4, and they are what people would use every week |
| D-16 | People chosen in a Project template get the Editor role on the new project, after the preview has said so | A task cannot be assigned to somebody outside the project. Adding them passes the check of FR-04.14 |
| D-17 | The editor and the table for many need a window of 768 px. Using a template once works on a phone | The same rule as for the other builders (`design-ui.md` section 11) |
