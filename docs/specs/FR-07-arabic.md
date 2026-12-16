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

## Edge cases

- Gantt charts keep time running left to right unless testing with Arabic readers shows otherwise.
- Numbers and item codes such as IT-142 are never reversed.
