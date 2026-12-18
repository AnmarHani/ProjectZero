# Time tracking: tickets TK-451 to TK-456

**Numbers.** The highest ticket number on `main` was TK-450, so these are TK-451 to TK-456. If the ticket vault already uses them, renumber them.

FR-25 is a "should" of M6. Nothing of it was built: Plane's edition has only the project switch `is_time_tracking_enabled` (`plane/db/models/project.py:100`, off by default), which templates already copy. The design gives the tables (`docs/design.md` 9.5: `od_proj_time_entry`, `od_proj_time_lock`), the permissions (`project.time.log` for members, editors and managers; `project.time.manage` for managers, 6.5) and where things are seen (`docs/design-ui.md`: a running timer in the top bar, time logged in the Properties panel, the Time tab of Your work with the TimesheetGrid, "No time logged this week.").

| Ticket | What | FR | Needs | State |
|---|---|---|---|---|
| TK-451 | The server: entries by timer and by hand, one running timer, the 12-hour stop, an item's time, the person's week, locking a period | FR-25.1, FR-25.3, FR-25.4 | FR-04 | done |
| TK-452 | The switch "Time tracking" on a project's Features page | FR-25.1 | TK-451 | done |
| TK-453 | Time in the Properties panel: the total, Start and Stop, Add time, the entries | FR-25.1, FR-25.4 | TK-451 | done |
| TK-454 | The running timer in the top bar, and the question after 12 hours | FR-25.1 | TK-451 | done |
| TK-455 | Your work, tab "Time": the week of the person, items by days | FR-25.3 | TK-451 | done |
| TK-456 | Locking a past period in a project's settings; managers change others' entries | FR-25.4 | TK-451, TK-453 | done |

Left for later, because each needs more than this: time on requests (the queue's own access rules, FR-25.1), comparing time with estimates (Plane's estimates in this edition are points, not hours, so FR-25.2 needs a decision on what to compare with), and time in dashboards, formulas and PDFs (FR-25.5, with M4 and M5).

## Rules for all of them

- **Where time can be logged.** On a work item of a project whose switch "Time tracking" is on, by a person who can open the item and holds `project.time.log` there. Elsewhere the item shows no time and the server answers `time_tracking_off` or 404. Entries already logged stay readable when the switch goes off.
- **Who sees it.** Whoever can open the item sees its total and its entries, with who logged them, the time and the note, like its comments. A person's week shows only their own entries.
- **Changing.** People change and delete their own entries; holders of `project.time.manage` change and delete anybody's in that project. Nobody adds, changes or deletes an entry on or before the project's locked date. A manager moves the date back to unlock. Locking and a change to someone else's entry are in the audit log, with IDs only.
- **The timer.** One running timer per person, kept by the database. Starting a timer while another runs stops the other first and says so. A timer left running for 12 hours is stopped at 12 hours by the upkeep job and marked; the person is asked for the right time the next time they open the app.
- **Days.** An entry belongs to the day it started, in the person's time zone. By hand, a day takes 1 minute to 24 hours, not in the future.
- **Moving and deleting.** Entries follow the item to another project (they hang on the item), and then the new project's switch and lock apply. They go with the item when it is deleted for good.

## TK-451: the server

- Tables `od_proj_time_entry` and `od_proj_time_lock` in `orgdesk/proj/time_models.py`, migration `0004_time`. The lock is one row per project with `locked_until`.
- Addresses under `/api/od/`: `items/{id}/time/` (read the item's time; add by hand), `items/{id}/time/timer/` (start), `time/timer/` (the caller's running or stopped-at-12-hours timer; stop it), `time/entries/{id}/` (change, delete), `time/week/?start=` (the caller's week), `projects/{id}/time/lock/` (read, set).
- The upkeep is a job every 15 minutes, as the Meetings' upkeep.
- Built as `orgdesk/proj/time_entries.py` (the rules), `time_views.py` and `routes/time_tracking.py`, tested in `tests/contract/test_time_entries.py` and swept by the canary with a note in each project. A timer of less than a minute counts one minute. Errors: `time_tracking_off`, `archived`, `locked` (with `locked_until`), `running`, `timer_running` and `invalid_time`, whose `fields` hold `invalid`, `in_future`, `out_of_range` or `too_long`. The audit log records only who logged the time, the day and the minutes. `project.time.log` and `project.time.manage` are no longer waiting for a milestone in the access matrix.

## TK-452: the switch

- "Enable time tracking" is the last switch on the project's Features page and in the window after a project is made. Plane already keeps it in `is_time_tracking_enabled` and saves it like the other switches, for those who may change the project's features; only the switch on the page was missing.
- Built as `orgdesk/time/feature-switch.tsx`, patch WK1. Plane's list of projects leaves the switch out, so the switch reads the project's details once when it has no value yet, and stays disabled until then.

## TK-453: time on the work item

- The section "Time" of the Properties panel, in the item page and the peek view, shows the item's total and how many entries it has, with a running timer counted as it goes. It shows nothing where the switch is off and nobody logged time on the item, and nothing to someone who cannot open the item.
- "Start timer" starts the person's timer on the item; a timer they had running elsewhere stops first, and a notice says how long it ran. "Stop timer" stops it. "Add time" asks for the day (today where the person is), the hours and minutes, from 1 minute to 24 hours, and a note.
- Each entry shows who, how long, the day and the note, five at first and the rest under "Show all". An entry its person may change has Change and Delete; Delete asks first. A running timer cannot be changed until it stops. A timer stopped at 12 hours is marked, with a notice to check its time.
- Where the switch is off the time stays, with a notice and no buttons. An archived item shows its time without buttons. A locked period is named in the section, and its entries have no Change or Delete.
- Built as `orgdesk/time/panel-section.tsx`, `entry-form.tsx`, `duration.ts` (tested in `duration.test.ts`), `refresh.ts` and `orgdesk/services/time.service.ts`, patch WK2. A change anywhere asks again for every time on screen, so the panel, the top bar and the week agree.

## TK-454: the timer in the top bar

- While the person's timer runs, the top bar shows it before the inbox: a dot, the item's key and the time so far, with a Stop button. The key opens the item; its name is in the tooltip. Nothing shows while no timer runs. On a phone only the time shows.
- The timer is asked for when the app opens, when the tab is looked at again, after any change to time on screen, and each minute while it runs, so a timer stopped in another tab or by the upkeep job goes away.
- A timer stopped after 12 hours brings a window, one timer at a time: "How long did you work on PRJ-12?", with the day, the 12 hours and the note ready to correct. "Save time" saves it and ends the question; "Later" asks again the next time the app opens.
- A timer that the person can no longer correct (its item cannot be opened any more, time tracking or their right to log went away, or its day is locked) keeps its 12 hours and asks nothing, so the question cannot come back for good. The server leaves it out of `asks`.
- Built as `orgdesk/time/running-timer.tsx`, patch WK3, with `use-minute-clock.ts` shared with the panel.

## TK-455: the week in Your work

- Your work has the tab "Time" after Drafts for whoever may log time in some project now, or has logged some. The timer's answer says so (`can_log`), so the tab costs no extra call: the top bar asks the same.
- The tab shows the person's own week: one row for each work item, with its key and name opening the item, one column for each day from the person's first day of the week, a total for each row and for each day, and the week's total at the top. Today's column is marked. Earlier and later weeks are one click away, and "This week" comes back. A running timer counts in its row as it goes. Time on items the person can no longer open is one row without names.
- Cells show `1:05`, and a screen reader hears "1 h 5 min". An empty week says "No time logged this week." The table scrolls sideways on a phone, with the item column kept in place.
- Time is logged and changed on the work item, not in the grid: the grid only shows it.
- Built as `orgdesk/time/week-tab.tsx` and `week.ts` (tested in `week.test.ts`), the page `app/(orgdesk)/your-work/time/page.tsx` and its route, and the tab in `orgdesk/your-work/use-profile-tabs.ts`. No Plane file changed.

## TK-456: the locked period

- Under the switch "Enable time tracking", while it is on, the project's settings show the locked period: "No period is locked", or "Time on or before Nov 30, 2026 is locked". A holder of `project.time.manage` has "Lock a period" (or "Change") and "Unlock"; the lock's answer says whether the reader may (`can_manage`), and everyone else only reads it. The day is today or earlier; the server says so for a later day. Every change is in the audit log, as TK-451 built it.
- A manager changes and deletes anybody's entry from the item's Properties panel (TK-453): the server marks each entry the reader may change, and the panel offers Change and Delete on those. A change to someone else's entry is in the audit log. Entries on or before the locked day have no buttons.
- Built as `orgdesk/time/lock-control.tsx`, in the switch's own panel from TK-452, so no Plane file changed.

With TK-456, every ticket of this plan is done. Left for later, as above: time on requests, time against estimates, and time in dashboards, formulas and PDFs.
