# Dates and batches in templates

A template can work out the dates of everything it creates, around your working days. It can also be used for many rows at once.

## Set the calendar

Open **Settings**, **General**, **Working days**. Choose the working days, the first day of the week and the holidays. The dates of templates, their previews and repeating work follow this calendar. Tasks that already exist keep their dates.

## Let one task follow another

1. Open a template under **Templates** and add a delivery task and a review task.
2. On the delivery task choose **Schedule by duration**. Start on the plan start date, enter **2** working days and choose **Apply schedule**. The first working day counts as day one.
3. On the review task choose **Schedule by duration**, select the delivery task as the preceding item and enter **1** working day.
4. Choose a start date and look at **Gantt preview** before you create the work.

With a start on Thursday, January 7, 2027, a week from Monday to Friday and a holiday on Monday, January 11, delivery takes Thursday and Friday. Review is on Tuesday, January 12.

## Write a rule

| Rule                       | Gives                                                               |
| -------------------------- | ------------------------------------------------------------------- |
| `START + 2 working days`   | The second working day after the start                              |
| `ONWORKDAY(START, "next")` | The start, or the next working day if it falls on a day off         |
| `WEEKSTART(START)`         | The first day of the week of the start, as your organization counts |

## Create many at once

Choose **Create many** on a published template. Each row of the table becomes one copy: up to 100 work items, 50 cycles or 20 projects.

1. Bring the columns of your spreadsheet into the same order and copy the rows without the headings.
2. Select the first cell and paste. Highlighted cells need a look, for example when two people have the same name.
3. Preview a row, then choose **Create**. You can leave the page while it runs.

If a row fails, choose **Correct these rows and try again**. The others stay as they are. For 24 hours you can choose **Take back**. Rows that somebody has changed since then stay.
