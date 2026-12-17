---
name: fr-17-automation
description: "Automation rules"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-13]
---

# FR-17: Automation rules

**Story:** As a department or project manager, I want simple rules, so that routine steps happen by themselves.

## Acceptance criteria

- **FR-17.1** The system shall let managers build rules with a trigger, optional conditions and one or more actions.
- **FR-17.2** Triggers shall include created, status changed, field changed, approved, target near or missed, and date reached.
- **FR-17.3** Actions shall include assign, set a field, change a working status, comment, notify, add a person to follow, and create a linked task.
- **FR-17.4** Rules shall act only within the department or project that owns them, and only with permissions their author has. A linked task may be created in a project where the rule's author may add tasks. It shall carry the request's number and no text from the request, unless the author wrote that text into the rule.
- **FR-17.5** Rules shall not approve, reject or skip an approval step.
- **FR-17.6** The system shall show each rule's recent runs and failures.

## Edge cases

- Rules that trigger each other stop after 10 steps and are reported.
- A rule that fails 10 times in a row is turned off and its author is told.
- The author leaves: the rule pauses until a manager takes it over.
