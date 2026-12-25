# Measuring a work day

Run the check on an idle machine. The test starts an isolated PostgreSQL database and Valkey instance and puts the API and the replay in one container. The network is internal, the API listens only on the container's loopback address and Compose publishes no ports. There are no mail or task workers. The database lives in memory and the session file stays inside the temporary container.

Use a fresh stack for each run. **Never restore a backup or supply application credentials.** The seed checks the database name, host, settings, workspace and accounts. Both `--yes` and `--force` keep those checks in place. A second seed in the same database stops before adding records.

## Check the setup

From the repository root, check that the local API test image matches this checkout. The stack also uses the PostgreSQL and Valkey images from the API tests. It never pulls images while measuring. If the API test image needs rebuilding, follow the project's capped builder procedure first.

Use Bash for the following steps. The unique project name keeps cleanup separate from other stacks. Keep the results directory until the report is complete.

```bash
set -eu
export PZ_LOAD_RESULTS="$(mktemp -d "$PWD/load-results.XXXXXX")"
printf 'Results directory %s\n' "$PZ_LOAD_RESULTS"
nproc
grep '^MemTotal:' /proc/meminfo
git rev-parse HEAD

run_load_trial() (
  set -eu
  project="pz-load-$(date +%s)-$$-$1"
  stack=(docker compose -p "$project" -f deployments/projectzero/compose.load.yaml)
  trap '"${stack[@]}" down' EXIT
  "${stack[@]}" run --rm -T replay "$@"
)

run_load_trial smoke
```

The smoke check creates five people, three projects and 200 work items. It exercises each of the 20 calls once. Continue only if all 20 succeed.

## Compare the two runs

Run these commands in the same shell. Allow time for migrations and seeding before each five-minute replay. Stop other builds and tests first.

```bash
run_load_trial off >"$PZ_LOAD_RESULTS/off.log"
run_load_trial on --compare-without-gate /results/off.json >"$PZ_LOAD_RESULTS/on.log"
cat "$PZ_LOAD_RESULTS/on.log"
```

For the first run only, the launcher creates a temporary settings file without `RouteGateMiddleware`. It never changes the deployed settings. Each run seeds 250 synthetic people, 40 projects and 100,000 work items with comments, labels and ten field values per item. The same fixed seed drives the data and each person's choices. The script uses one threaded Django server process. The API, database and replay share the host.

The command inside each container runs `pz_load_seed --yes --people 250 --projects 40 --items 100000 --sessions /tmp/load.json`. The seed grants project access through the access service. Only the 50 signed-in people participate in the replay. The launcher runs `load_replay.py --base-url http://127.0.0.1:8765 --plan /tmp/load.json --sessions 50 --minutes 5`. Each session verifies its synthetic identity and obtains a CSRF token before the 15-second warm-up. People pause about a second between calls. The mix covers project lists, boards, work item details, comments, search, notifications, Home, custom field values and creating and editing work items.

## Interpret the results

Copy the machine details, commit, worker count and table into your measurement notes. Keep both JSON results. An incomplete run or a single failed call invalidates the comparison. Subtracting the first run's p95 from the second gives the observed difference in milliseconds for each call. A negative difference can reflect ordinary variation. Repeat both runs before treating a small difference as significant.

The target is 95% of page requests to finish within one second under the stated load. This test records API response times, including response bodies. It excludes browser rendering, the network to the user and background workers. A deployment decision also needs measurements on the target hardware. The separate 12-card dashboard target needs its own test.

## Measure a saved dashboard

Use the same isolated function in a fresh results directory. The route gate stays enabled. The dashboard trials replace the link field with a formula, add five request queues and invite three synthetic readers to the same dashboard. The last three accounts do not participate in the background load.

```bash
run_load_trial dashboard-smoke
run_load_trial dashboard
```

For comparison with the deployment’s default worker count, move those results aside and run `run_load_trial dashboard-asgi`. This starts two Uvicorn workers in the isolated test container. It still uses the synthetic settings and local loopback address.

The smoke test uses 15 people, 10 projects, 200 work items and 40 requests. It runs one round per reader alone and then with one background session. The full trial uses 250 people, 40 projects, 100,000 work items and 2,000 requests. It runs 20 rounds per reader alone and with 50 other sessions. Each background session reuses the workday mix from the baseline. Each round starts 12 authenticated POSTs together and waits for the last body. The first round for each reader in each phase requests fresh numbers and reports its duration as `refresh_ms`. The remaining rounds behave like ordinary visits. All rounds count toward the overall p95. The time includes network and API work inside the disposable stack. It excludes browser layout and chart drawing.

Each trial writes `dashboard.json` and `dashboard-plans.txt`. Move the smoke results aside to retain them before the full run. Require a complete result and check the returned counts for each role before interpreting latency. A widget error invalidates the round even if its HTTP response was successful. The script runs PostgreSQL’s execution plan analysis after the timed rounds. Keep raw plans local and include the observed costs in the dashboard report.
