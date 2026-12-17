#!/bin/sh
# Run the API tests in Docker.
#   test-api.sh ours [pytest arguments]    our tests, with our settings and our own database
#   test-api.sh plane [pytest arguments]   Plane's suite, about 15 minutes, expected: 1857 passed, 4 failed
#   test-api.sh run <command>              any other command in the test container
#   test-api.sh down                       remove the test containers
# The test container reads apps/api/.env, so the values Plane's tests expect are passed here.
set -e
cd "$(dirname "$0")/../.."

dc() { docker compose -f docker-compose-test.yml -p orgdesk-test "$@"; }
in_container() {
  dc run --rm -T -v "$PWD:/repo:ro" -e ORGDESK_REPO=/repo \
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
  ours) in_container pytest --ds=orgdesk.settings.test -c pytest-orgdesk.ini -q -p no:cacheprovider "$@" ;;
  plane) in_container pytest -q -p no:cacheprovider "$@" ;;
  run) in_container "$@" ;;
  down) dc down -v ;;
  *) sed -n '2,7p' "$0" >&2; exit 2 ;;
esac
