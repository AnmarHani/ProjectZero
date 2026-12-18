---
name: fr-07-arabic
description: "Arabic and right-to-left layout"
project: ClickUp
type: spec
status: validated
priority: must
requires: []
---

# FR-07: Arabic and right-to-left layout

**Story:** As an Arabic speaker, I want the tool in Arabic with a natural layout, so that I can work comfortably.

## Acceptance criteria

- **FR-07.1** The system shall offer English and Arabic, chosen by each person, with a default set by org admins.
- **FR-07.2** WHILE Arabic is selected, the system shall mirror the layout, including navigation, tables and forms.
- **FR-07.3** The system shall let admins and department managers enter names, labels and help text in both languages, and shall fall back to the other language when one is missing.
- **FR-07.4** The system shall show mixed Arabic and English text in the correct order.
- **FR-07.5** PDFs and emails shall use the language of the report or recipient, with correct Arabic letter joining.
- **FR-07.6** Every new piece of interface text shall exist in both languages before release.
- **FR-07.7** Whatever one person defines for others to choose from shall take a name in English and in Arabic: departments, folders, teams, roles, status sets, request types with their questions, options and approval steps, statuses, states and labels of a project, custom fields with their options, templates, home shortcuts, and views and dashboards that are shared. One of the two is enough; the other language then shows that one. Plane's standard states have both names from the start.
- **FR-07.8** Whatever people write for a piece of work shall have one text, in the language they wrote it in: titles, descriptions, comments, answers in a form, stickies, pages, cycles, modules and the names of projects.
- **FR-07.9** WHERE AI is switched on, each form with names in both languages shall have one action "Translate" that fills in every text that is missing in the other language, for the whole form at once. It shall never overwrite a text that is there. The person sees and can change every proposal before saving.
  - _As built (TK-086)._ The button reads "Translate 14 texts" and sends the texts to `POST /api/od/ai/fill` in one call, cut in parts when a form is too big for the AI server. It is on departments, teams, roles, folders, new request types, every tab of the request type builder, custom fields with their options, the states and labels of a project, and the help links and home shortcuts in Branding. A filled text says "Proposed by AI" until someone changes it, one Undo takes the whole press back, and Stop ends it. In the builder, filled texts go into the draft as typing does, and nobody sees them before Publish.

## Edge cases

- Gantt charts keep time running left to right unless testing with Arabic readers shows otherwise.
- Numbers and item codes such as IT-142 are never reversed.
