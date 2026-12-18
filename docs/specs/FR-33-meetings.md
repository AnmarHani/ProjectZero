---
name: fr-33-meetings
description: "Meetings as a work item type, created by themselves from Calendly bookings"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-04, FR-06, FR-09]
---

# FR-33: Meetings and Calendly

**Story:** As a project manager, I want a meeting that a client books in Calendly to appear in my project by itself, with its time, place and participants, so that nobody copies it by hand and the outcome is written where the work is.

**The rule in one sentence:** a booking of a Calendly event type that an org admin has linked to a project becomes a Meeting in that project; every other booking is ignored, and nothing about it is kept.

Calendly's API was read on its official pages on 2026-12-17. `docs/design.md` section 11.12 names the calls and the fields.

## Acceptance criteria

**The Meeting**

- **FR-33.1** The system shall provide one work item type "Meeting" of the category Task, in every project. A Meeting is a work item: it has a title, a description for notes and the outcome, a status, assignees, comments and files, and it follows the access rules of its project.
- **FR-33.2** A Meeting shall also have a start and an end with date and time, a place, a join link, and a list of participants with a name and, where known, an email address.
- **FR-33.3** The system shall let a person who may add work items to a project create a Meeting by hand in the "New work item" window, and change its time, place, join link and participants afterwards.
- **FR-33.4** The system shall show a Meeting in Plane's list, board, table and calendar layouts on the day it takes place, with its time, and shall show times in the reader's own time zone.
- **FR-33.5** The system shall write a Meeting's day into Plane's start date and due date. IF somebody changes those two dates by hand, THEN the system shall put them back within 15 minutes.

**The connection**

- **FR-33.6** The system shall let holders of the permission `org.meetings.manage` connect one Calendly organization on the settings page "Meetings", by entering a personal access token of an owner or admin of that organization.
- **FR-33.7** WHEN a token is entered, the system shall test it before saving and shall say in plain words what is wrong: refused, a missing scope with its name, no right to read the whole organization, or Calendly not reachable. It shall test the saved token again on request.
- **FR-33.8** The system shall store the token encrypted and shall never show it again, send it back to a browser or write it to a log.
- **FR-33.9** Before the token is saved, the page shall say that the system will read the upcoming meetings of the whole Calendly organization every 15 minutes and keep only those of linked event types.
- **FR-33.10** The system shall list the event types of the Calendly organization on that page and let the same people link each one to a project, change the link or remove it. Before a link is saved, the page shall say who will see the participants. WHEN a link is made, changed or removed, the system shall tell the managers of the projects concerned.
- **FR-33.11** The system shall record connecting, disconnecting and every change of a link in the audit log, with IDs only.

**From booking to Meeting**

- **FR-33.12** WHILE Calendly is connected, the system shall read the meetings that start within the next 60 days every 15 minutes, and shall create one Meeting for each booking of a linked event type, in the linked project.
- **FR-33.13** The system shall never create a Meeting for a booking that has already started, and shall store nothing about a booking whose event type is not linked.
- **FR-33.14** The system shall assign a Meeting to those hosts whose email address in Calendly is the address of an active account that may edit work items in the project. A Meeting shall give nobody access to a project.
- **FR-33.15** The system shall show a participant as a person of the organization only when their email address is the address of an active account. Participants shall get no account, no notice and no email from the system, whether they are matched or not.
- **FR-33.16** WHEN a meeting is moved to another time in Calendly, the system shall keep the same Meeting, give it the new time, and show when it was moved and from which time.
- **FR-33.17** WHEN a meeting is cancelled in Calendly, the system shall keep the Meeting, set it to the project's cancelled status, and show who cancelled it (the host or the person who booked) and the reason given.
- **FR-33.18** WHILE a Meeting follows Calendly, its time, place, join link and participants shall be those of Calendly and shall not be editable in the system. Its title, description, status, labels, comments and the assignees added by hand shall belong to the system, and reading Calendly shall never overwrite them.
- **FR-33.19** IF a Meeting that came from Calendly is deleted in the system, THEN the system shall not create it again, also when the meeting is moved in Calendly afterwards.
- **FR-33.20** The system shall create at most one Meeting per booking, also when two readings run at the same time.

**When Calendly does not answer**

- **FR-33.21** IF Calendly refuses the token, THEN the system shall stop reading, show this on the settings page, and tell the holders of `org.meetings.manage` once.
- **FR-33.22** IF Calendly cannot be read for one hour, THEN the system shall show since when on the settings page and tell the same people once. It shall go on trying every 15 minutes and shall leave existing Meetings as they are.
- **FR-33.23** The system shall keep to the number of calls Calendly allows: when Calendly says the limit is reached, it shall wait as long as Calendly says and go on.

**Personal data of people outside the organization**

- **FR-33.24** Names, email addresses and answers of participants shall be shown only inside the Meeting, to people who can open it. They shall not appear in the audit log, in notices, in emails, in logs, in background job records, in exports, in dashboards, in search results or in text sent to the AI server.
- **FR-33.25** The system shall store no phone number, no cancel link and no reschedule link of a participant.
- **FR-33.26** The system shall remove the answers of participants 30 days after a Meeting has ended. For a cancelled Meeting it shall remove the names, email addresses and answers 30 days after the cancellation. The Meeting itself stays.
- **FR-33.27** WHEN a Meeting is deleted, the system shall remove its participants, place and join link within 15 minutes.
- **FR-33.28** WHEN the connection is removed, the system shall delete the token and every link at once. Meetings already created shall stay in their projects, shall no longer follow Calendly, and shall then be editable like Meetings made by hand. The page shall say so before the connection is removed.
- **FR-33.29** The system shall provide a command on the server that removes one email address, with its name and answers, from every Meeting, and records how many Meetings were changed, without the address.

**After a Meeting** (added 2026-12-18 at the owner's request)

- **FR-33.30** WHEN a Meeting has ended and its work item is still open, the system shall ask each of its assignees who may edit work items in the project, the next time they open the app, whether it is done. A work item is open while its status is in neither the Completed nor the Cancelled group. The answers are "Done", which sets the project's first Completed status; "Didn't happen", which sets its first Cancelled status; "Keep open", after which that person is not asked about it again; and "Later", after which they are asked again a day later.
- **FR-33.31** The system shall ask only about Meetings that ended within the last 30 days, at most 10 at a time with the most recent first, and never about a Meeting that was cancelled in Calendly or whose work item was deleted or archived. A Meeting that anybody closes is no longer asked about.
- **FR-33.32** "Done" and "Didn't happen" shall change the status as the person who answers, through the same update as a change made by hand, so that the history names them and the same rules hold.
- **FR-33.33** WHILE a Meeting follows Calendly, the system shall read after it ends, and once more a day later, whether its host marked its invitees as no-shows in Calendly, and the question shall say so: "Calendly: marked as a no-show" when every invitee was marked, and "Calendly: some were marked as no-shows" when some were. Calendly says nothing about whether a meeting took place, so the system shall never close a Meeting by itself. It keeps only "all", "some" or nothing, never who was marked.
- **FR-33.34** The question shall show the Meeting's title, project and time, and no participant. Nothing about it shall appear in notices, emails, logs or the audit log.

## Edge cases

- A group meeting with several bookings is one Meeting. At most 50 participants are kept; the Meeting says how many more there are.
- A meeting with several hosts: every matched host who may edit work items in the project is assigned. The others are named as hosts and get nothing.
- The host changes in Calendly: the assignee that came from Calendly follows. Assignees added by hand stay.
- A meeting booked more than 60 days ahead appears when it comes within 60 days. A Meeting that is moved to a time beyond 60 days keeps following Calendly.
- The first reading after a link is made creates the upcoming meetings of that event type, also those booked before the link existed, at most 100 per reading. Past meetings are never brought in.
- A link is removed: its Meetings stay where they are and become editable. If the same event type is linked again, they follow Calendly again, in the project they are in.
- The project of a link is changed: Meetings already created stay in the old project.
- The project of a link is archived: no new Meetings are created there, and the page marks the link. The project is deleted: the link goes with it.
- The join link does not exist yet when the booking is read: the Meeting says so, and the link is filled in at a later reading.
- A meeting by phone: the Meeting says "Phone call". The number stays in Calendly.
- A Meeting with no assignee is asked of nobody. A Meeting whose project has no status in the Completed group offers no "Done", and one with none in the Cancelled group offers no "Didn't happen".
- Two assignees: the first who answers "Done" or "Didn't happen" closes it for both. "Later" and "Keep open" are each person's own.
- A host marks a no-show more than a day after the meeting: the question that is still open does not learn of it.
- A Meeting is finished or cancelled by hand, and Calendly then cancels it: the status set by hand stays.
- The token is replaced by one of another Calendly organization: refused. The first organization is disconnected first.
- The server's secret key changed: the saved token can no longer be read, and the page asks for it again.
- The server reaches the internet only through a proxy: its address is a setting of the deployment.

## Not in this version

- A connection of one's own for each person, and bookings that land as personal tasks.
- Calendly's webhooks. They need a public address, and this system stands behind a firewall.
- Other sources of meetings, such as Google Calendar or Outlook.
- Creating, moving or cancelling a Calendly booking from the system. Calendly's API offers no rescheduling.
- Marking who did not come.
- Sorting a list by the time of day, and moving a Meeting by dragging it in the calendar.

## Decisions made for you

| # | Decision | Why |
|---|---|---|
| D-1 | A Meeting is Plane's work item with one row of ours beside it for time, place and participants. Custom fields are not used for these | Plane keeps dates without a time. A custom field for one work item type of a project is not built, so it would show on every task. A Person field holds one person and cannot hold somebody without an account. The data of outside people must sit in one place that can be emptied |
| D-2 | One connection for the organization, made by an org admin. No personal connections | One token, one page and one reading every 15 minutes, against 250 tokens and 250 readings. A personal token would keep each person in control, but every person would have to create one in Calendly, and the system would hold 250 secrets. The cost of the choice is that the token can read every meeting of the Calendly organization; FR-33.9 and FR-33.13 limit what is kept |
| D-3 | Only linked event types become Meetings. Nothing lands as a personal item of the host | "Linked or ignored" is one sentence. Bringing in everything would store the meetings of every employee, with the names of everybody they meet, because an admin's token can read them. A personal task has no time, place or type, so it would be a second kind of meeting |
| D-4 | The org admin makes the links and the project's managers are told | One page. A list of all event types on every project's settings page would show their names to every project manager |
| D-5 | Calendly wins for time, place and participants; the system wins for everything people write here | The real time is the one in Calendly's invitation. What people write here does not exist in Calendly |
| D-6 | The system reads Calendly every 15 minutes, 60 days ahead | Calendly's webhooks cannot reach a server behind a firewall, and its list has no "changed since". For 250 people with three bookings each a week this is about 70 calls per reading, far below the limit of 500 a minute on paid plans; on the Free plan (50 a minute) one reading takes about two minutes |
| D-7 | Nobody is told by the system when a Meeting is created, moved or cancelled | Calendly already sends its own emails to the host and the participants |
| D-8 | Answers go after 30 days, cancelled participants after 30 days, and names of people who were met stay with the Meeting | The record of who was met is the point of the item (A-10). The answers and the people of a meeting that never took place are not needed for it |
| D-9 | After a Meeting, its assignees are asked once whether it is done; nothing closes it by itself | Calendly knows whether a meeting was cancelled, and whether the host marked an invitee as a no-show by hand. It does not know whether a meeting took place or went well, so the only reliable answer is the person's. A no-show mark is shown as a hint, and the person still decides |
| D-10 | "Done" and "Didn't happen" are Plane's own status change, made by the person's window; the server keeps only "Later" and "Keep open" | The change then has the person's name in the history and passes the same checks as one made by hand, and no second way to change a status exists |
