---
name: fr-32-ai-task-assistant
description: "AI that helps create, organize and find work"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-31, FR-04, FR-06]
---

# FR-32: AI task assistant

**Story:** As an employee, I want to tell the AI what I need in my own words, so that it sets up and organizes my work for me to confirm.

Tasks, sub-tasks and search come in M2. Requests (FR-32.5) follow in M3.

## Acceptance criteria

- **FR-32.1** The system shall turn pasted notes or a plain sentence into one or more proposed work items or personal tasks, with title, description, priority, dates and assignee where the text gives them.
- **FR-32.2** The system shall propose sub-tasks for an existing work item.
- **FR-32.3** The system shall summarize a work item and its comments, and a cycle or project for a chosen period.
- **FR-32.4** The system shall answer questions such as "what is overdue for my team?" by building a normal filter, and shall show that filter with its results.
- **FR-32.5** The system shall suggest the right request type from a plain sentence and fill in its form as a draft.
- **FR-32.6** The system shall propose changes to several work items at once, such as new priorities, dates or assignees.
- **FR-32.7** The system shall show every proposed change as an editable list, and shall save only the ones the person confirms.
- **FR-32.8** The assistant shall work with the permissions of the person using it. It shall never read, count or mention anything that person cannot open.
- **FR-32.9** The assistant shall not approve, reject, send back or submit requests, delete anything, or change people, roles, access or settings.
- **FR-32.10** The audit log shall record confirmed changes to work items and requests under the person's name, marked as made with AI help. Nothing about a personal task is recorded.
- **FR-32.11** The assistant shall open inside Plane's existing places: the command menu, the new work item window, the work item page, the page editor, the header of a work item list and the request catalogue.

## Edge cases

- Text inside a work item, comment or file that tries to give the AI instructions is treated as content, not as a command.
- The AI names a person, project or label that does not exist or that two things share: the field is left empty and marked for the person to fill in.
- The model returns something that does not fit the expected shape: nothing is saved, and the person is asked to try again.
- The text is longer than the model can read: the person is told how much was used.
- The server is slow: the person can keep working and is told when the answer is ready.
