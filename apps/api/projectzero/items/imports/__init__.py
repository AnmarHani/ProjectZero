# SPDX-License-Identifier: AGPL-3.0-only

"""Work items from a CSV or Excel file.

- `names` finds the field that a column is about, by its name in either language
- `cells` reads one cell as a date, a number or a list
- `offer` says what the project offers to the file: its fields, statuses, labels, people and so on
- `plan` turns the rows into work items to make, with the problems of each row. It writes nothing
- `work` keeps the file, makes the work items as a job, and takes them back
"""
