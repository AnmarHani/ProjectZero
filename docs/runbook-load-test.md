# The load test

For the person who runs the server. It says how to check that the server answers fast enough when many people work at once (NFR-01): with 250 accounts, 50 people active at the same time and 100,000 work items, 95% of answers within one second.

Run it before launch, and again at the end of M2 and M4. It takes about half an hour, most of it for filling the copy.

## Use a copy, not the server people work on

The test adds 250 made-up people, 20 projects and 100,000 work items. While they are there, they show in member lists, searches and counts. So run it on a second server that has the same size as the real one:

1. Restore the newest backup on the second server, as "Restore on a new server" in [Backups and restoring](runbook-backup.md) says, up to step 7. Keep to the three rules under "Test that a backup can be restored", above all the one about the email relay.
2. Give it its own address, which the test computer can reach.

## Fill the copy

On the copy, from the root of the repository, with the short name from the backup runbook:

```sh
orgdesk exec api python manage.py od_load_seed --yes --sessions /tmp/load.json
orgdesk cp api:/tmp/load.json load.json
```

The first command first says what it will make. It prints one line for each project it fills, and takes a few minutes. The file `load.json` signs 50 of the made-up people in for two days. Keep it to yourself, and delete it after the test.

## Run the test

From a computer in the same place as most people who will use OrgDesk, with Python 3.10 or later and nothing else installed:

```sh
python3 scripts/orgdesk/load_test.py --base https://copy.example.org --plan load.json
```

For two minutes, 50 people each ask one of the 20 calls that the screens of a list and of a work item ask most, wait about a second, as a person reading a screen does, and ask the next. The first 15 seconds are not counted.

The table shows each call's median, 95th percentile and slowest answer in milliseconds. The line that starts with `NFR-01` says `yes` or `no`. A call that failed is named with its status. The result counts only when no call failed.

`--json result.json` also writes the figures to a file, to compare with the next run. `--pause 0` lets everyone ask without waiting, which shows how much more the server can take.

## Take it out again

```sh
orgdesk exec api python manage.py od_load_seed --remove --yes
rm load.json
```

This removes every person, project and field the seed made, and nothing else. It works too after a seed that stopped half way. If the copy is no longer needed, delete it as the backup runbook says.

## A first result to compare with

On 18 December 2026 the test ran on one cloud computer with 4 cores and 15 GB, which held the server, the database and the test together. With 20 people, 95% of answers came within 617 ms. With 50 people, the 95th percentile was 2.3 seconds, so a machine of that size is too small for 50 people at once. Lists of work items were the slowest calls. A real server that holds only OrgDesk does better, and only its own result counts.

## What it does not measure yet

- A dashboard of 12 cards within three seconds (NFR-02). The cards' figures come with the dashboards page. They are added to this test then.
- Sorting and grouping a list by a custom field. They are added when lists can do it. The values of custom fields on a page of rows are measured already.
- Writing. Every call reads. Saving a work item takes about as long as opening it, and people read far more often than they write.
