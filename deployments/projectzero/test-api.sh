#!/bin/sh
# Run the API tests in Docker.
#   test-api.sh ours [pytest arguments]    our tests, with our settings and our own database
#   test-api.sh plane [pytest arguments]   Plane's suite, about 15 minutes, expected: 1857 passed, 4 failed
#   test-api.sh run <command>              any other command in the test container
#   test-api.sh down                       remove the test containers
# The test container reads apps/api/.env, so the values Plane's tests expect are passed here.
set -e
cd "$(dirname "$0")/../.."

# Another copy of the repository needs a database of its own: PZ_TEST_PROJECT=projectzero-test-27 test-api.sh ours
project=${PZ_TEST_PROJECT:-projectzero-test}
[ "$project" = projectzero-test ] || docker tag projectzero-test-api-tests "$project-api-tests"

dc() { docker compose -f docker-compose-test.yml -p "$project" "$@"; }
# One run at a time for each database, and two on this machine, or three while 4.5 GB of memory are
# free. The others wait for their turn.
exec 8>"/tmp/$project-database.lock"
flock 8
while :; do
  exec 9>/tmp/projectzero-test.lock
  flock -n 9 && break
  exec 9>/tmp/projectzero-test-2.lock
  flock -n 9 && break
  if awk '/MemAvailable/ { exit $2 < 4500000 }' /proc/meminfo; then
    exec 9>/tmp/projectzero-test-3.lock
    flock -n 9 && break
  fi
  sleep 2
done

in_container() {
  dc run --rm -T -v "$PWD:/repo:ro" -e PROJECTZERO_REPO=/repo \
    -e ENABLE_SIGNUP=1 -e APP_VERSION= -e USE_MINIO=0 \
    -e WEB_URL=http://localhost:8000 -e APP_BASE_URL=http://localhost:3000 \
    -e ADMIN_BASE_URL=http://localhost:3001 -e SPACE_BASE_URL=http://localhost:3002 \
    -e LIVE_BASE_URL=http://localhost:3100 \
    -e CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001,http://localhost:3002,http://localhost:3100 \
    api-tests "$@"
}

what=$1
[ $# -gt 0 ] && shift
case "$what" in
  ours) in_container pytest --ds=projectzero.settings.test -c pytest-projectzero.ini -q -p no:cacheprovider "$@" ;;
  plane) in_container pytest -q -p no:cacheprovider "$@" ;;
  run) in_container "$@" ;;
  down) dc down -v ;;
  *) sed -n '2,7p' "$0" >&2; exit 2 ;;
esac
