# ProjectZero browser acceptance tests

Use the disposable Cedar workspace to test work items, forms, imports, dashboards, automations, writing help, access and settings. Run **one heavy build or test at a time** on this machine. Run commands from the repository root with the pnpm version in `package.json`.

## Prepare a local build

On a fresh checkout, follow the [API test prerequisites](../../apps/api/tests/RUNNING_TESTS.md#prerequisites) to create `apps/api/.env`. Running `./setup.sh` again overwrites existing environment files.

Install dependencies and Chromium. Set `CHROMIUM_EXECUTABLE` to an existing Chromium binary to skip the browser download.

```sh
pnpm install --frozen-lockfile
pnpm --filter=projectzero-e2e exec playwright install chromium
docker compose -p projectzero-test -f docker-compose-test.yml build api-tests
mkdir -p apps/api/plane/logs apps/api/plane/static-assets/collected-static
```

Use a web build with same-origin URLs. Rebuild after changing the web app or shared packages.

```sh
export VITE_API_BASE_URL= VITE_WEB_BASE_URL= VITE_WEB_BASE_PATH=
export VITE_ADMIN_BASE_URL= VITE_ADMIN_BASE_PATH=/admin
export VITE_SPACE_BASE_URL= VITE_SPACE_BASE_PATH=/spaces
export VITE_LIVE_BASE_URL= VITE_LIVE_BASE_PATH=/live
pnpm turbo run build --filter=web --concurrency=1
```

A build replaces the folder that a running stack serves, and every page answers 404 until its frontend starts again.

```sh
docker compose -p projectzero-e2e -f packages/projectzero-e2e/compose.yaml restart web
```

Run the Plane comparison once before the browser tests with `deployments/projectzero/test-api.sh plane`. Compare failures by test name against the baseline in the API test instructions.

## Start and seed

```sh
docker compose -p projectzero-e2e -f packages/projectzero-e2e/compose.yaml up -d --wait
```

The API runs migrations and `python manage.py pz_e2e_seed` once on an empty database. The command requires `PZ_E2E=1` and checks the database host and name. It refuses to replace existing accounts. Only the browser frontend listens on the host, at `http://127.0.0.1:18074`. The API, database, cache, fake AI server and two workers share an internal network. The workers start after seeding. `automation-worker` handles work item changes, formulas and project rules. `jobs-worker` runs template batches and imports of work items, and nothing else. Mail and all other jobs stay off.

The test accounts use the pattern `admin-en@e2e.example.com` with roles `admin`, `department`, `manager`, `member` and `viewer` in `en` and `ar`. The fixture password is in `tests/helpers.ts`. Use these accounts only in this disposable stack.

## Run one scenario

```sh
pnpm --filter=projectzero-e2e exec playwright test path.spec.ts --project=chromium-desktop
```

Use `chromium-phone` for the 390 × 844 screen. Append `-ar` to either project name for Arabic. With no project or file filter, Playwright runs the suite one case at a time. Many scenarios run only at the size and in the language that they are about, and skip themselves elsewhere.

The automation scenario checks that a manager can build an automation on the canvas (in the list on a phone) and publish it, that a member cannot see it and that creating a work item causes a real comment and a run. It removes the automation, its copy and the work item when it finishes.

```sh
pnpm --filter=projectzero-e2e exec playwright test automations.spec.ts --project=chromium-desktop --project=chromium-phone-ar
```

Each screen checks the language, visible promotion text and serious or critical axe findings. Arabic runs also check the document direction and write screenshots under `packages/projectzero-e2e/screenshots/ar/`. Inspect the screenshots for clipping, alignment and reversed navigation. A Reader may comment, and every other edit stays disabled. Emergency access is read-only.

## Start again

The scenarios change the fixture. To repeat a complete run, stop only this stack and repeat the start command. The temporary database disappears when its container stops.

```sh
docker compose -p projectzero-e2e -f packages/projectzero-e2e/compose.yaml down
```
