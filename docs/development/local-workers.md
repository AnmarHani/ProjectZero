# Calculated fields on a local preview

Saving a formula queues a calculation for the existing work items in its scope. The regular application workers handle that queue in production. A local preview with those workers stopped can still evaluate **Try it on** while older rows have no result.

The local Compose override includes the opt-in `formulas-only` profile. From the repository root, with the local API already running on the current image, start the formula service.

```sh
docker compose --profile formulas-only up -d --no-deps --no-build formula-worker
docker compose --profile formulas-only ps formula-worker
```

The command assumes the local Compose configuration includes [docker-compose.override.local.yml](../../docker-compose.override.local.yml). If you select files manually, include the same Compose files and project name you used to start the API. Recreate the service after changing the API image.

To check a result, save a formula such as `{Logged time} * 60` in a test project. On a task with 90 completed minutes the column should show 90. Reload the table after the batch finishes. Large projects can require several batches. The page on [fields that calculate](../guides/more/formulas.md) says which entries count.

Each pass takes up to 25 due jobs, including recalculation after a definition change, updates to related items and daily date calculations. It processes work item changes only while formulas are their sole listener. Other job kinds, including queued mail, remain untouched. A warning about unrelated waiting jobs can therefore remain visible.

Stop just this service before switching back to the regular application workers.

```sh
docker compose --profile formulas-only stop formula-worker
```
