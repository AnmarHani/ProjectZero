---
name: fr-21-clients
description: "Clients"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-04]
---

# FR-21: Clients

**Story:** As a project manager, I want clients linked to projects, so that I can report on everything we do for each one.

## Acceptance criteria

- **FR-21.1** The system shall store clients with a name, logo, contacts, notes and custom fields.
- **FR-21.2** A project may have several clients, and a client several projects.
- **FR-21.3** A client page shall list its projects, progress and past reports, limited to what the viewer may open.
- **FR-21.4** Clients and their contacts shall not be able to sign in.

## Edge cases

- A client with projects can be archived but not deleted.
- Contact details are visible only to people with access to one of that client's projects.
