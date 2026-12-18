# The settings page "Meetings": tickets TK-442 and TK-443

Added on 2026-12-18. The server side of connecting Calendly and linking its event types to projects is on main (TK-234, TK-235, and "Read now"), but no page in the web app uses it yet, so an admin cannot connect Calendly. These two tickets add the page of section 8.24 in [design-ui.md](../design-ui.md), with every text in both languages from its table. Endpoints are in section 11.12 of [design.md](../design.md). Spec: FR-33.6 to FR-33.11 and FR-33.21 in [FR-33](../specs/FR-33-meetings.md).

**Numbers.** The highest ticket number in this repository was TK-441, so these are TK-442 and TK-443. If the ticket vault already uses them, renumber these and keep the order.

| Ticket | Title | Spec | Needs | Branch |
|---|---|---|---|---|
| TK-442 | The page "Meetings": the Calendly connection | FR-33.6 to FR-33.9, FR-33.21 | TK-234 | `feat/tk-442-meetings-settings` |
| TK-443 | The page "Meetings": where booked meetings go | FR-33.10, FR-33.11 | TK-442, TK-235 | `feat/tk-443-meetings-links` |

## TK-442: the Calendly connection

- The page joins the workspace settings after "AI" (patch W15: `TOrgdeskSettingsPage`, `WORKSPACE_SETTINGS`, the Administration group) as `/settings/meetings`, in `app/(orgdesk)/routes.ts`. `me/` lists it for holders of `org.meetings.manage`, and `orgdesk/settings/pages.ts` counts it as built.
- `orgdesk/meetings/settings/`: before a connection, the sentence on what the token is used for, the token field with its help, and "Connect". After: "Connected as {name} since {date}.", "Test the connection" and "Disconnect", the token field saying a token is saved with "Replace token", and the status line with "Read now".
- The result of "Connect" and of "Test the connection" stays inline under the field, with the server's sentence. "Disconnect" asks first with the dialog's text.
- Loading: skeleton rows. Error: "The Meetings settings could not be loaded." with "Retry".
- Built as `orgdesk/meetings/settings/root.tsx` and `connection.tsx`, with `services/meetings-settings.service.ts`. Two lines are not in the design's table and were added: "Calendly has not been read yet." for a connection that no reading has followed, and "Tested at {time}." under a test's result. The next try of a failing connection is the last try plus the reading interval.

## TK-443: where booked meetings go

- A table of Calendly's event types with Plane's project dropdown in each row, the row marks (switched off, no longer in Calendly, archived project), "Read the list again", the empty line and the line for a list that could not be read.
- Choosing a project asks first with the link dialog, which says who will see the participants and that the project's managers are told; choosing "Not linked" asks with the unlink dialog. The foot line says what the audit log keeps.
- Built as `orgdesk/meetings/settings/links.tsx`, shown under the connection once a token is saved, and read again when a new token is saved. A row's project stays in its dropdown when the project is archived or no longer nameable, so the row still shows where it points. A row Calendly no longer has can only be unlinked. Four lines are not in the design's table and were added: the "Project for {type}" label of each dropdown, "The list of event types could not be loaded.", and "Linking" and "Removing the link" while the dialog saves.
