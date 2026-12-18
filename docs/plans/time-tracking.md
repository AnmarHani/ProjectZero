# Time tracking: tickets TK-451 to TK-456

**Numbers.** The highest ticket number on `main` was TK-450, so these are TK-451 to TK-456. If the ticket vault already uses them, renumber them.

FR-25 is a "should" of M6. Nothing of it was built: Plane's edition has only the project switch `is_time_tracking_enabled` (`plane/db/models/project.py:100`, off by default), which templates already copy. The design gives the tables (`docs/design.md` 9.5: `od_proj_time_entry`, `od_proj_time_lock`), the permissions (`project.time.log` for members, editors and managers; `project.time.manage` for managers, 6.5) and where things are seen (`docs/design-ui.md`: a running timer in the top bar, time logged in the Properties panel, the Time tab of Your work with the TimesheetGrid, "No time logged this week.").

| Ticket | What | FR | Needs | State |
|---|---|---|---|---|
| TK-451 | The server: entries by timer and by hand, one running timer, the 12-hour stop, an item's time, the person's week, locking a period | FR-25.1, FR-25.3, FR-25.4 | FR-04 | done |
| TK-452 | The switch "Time tracking" on a project's Features page | FR-25.1 | TK-451 | done |
| TK-453 | Time in the Properties panel: the total, Start and Stop, Add time, the entries | FR-25.1, FR-25.4 | TK-451 | planned |
| TK-454 | The running timer in the top bar, and the question after 12 hours | FR-25.1 | TK-451 | planned |
| TK-455 | Your work, tab "Time": the week of the person, items by days | FR-25.3 | TK-451 | planned |
| TK-456 | Locking a past period in a project's settings; managers change others' entries | FR-25.4 | TK-451, TK-453 | planned |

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
