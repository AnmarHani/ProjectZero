#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only
# Installs an update or makes a backup when an admin asks for it in the app.
#
# This service can do everything on the server, and the app can do nothing there. Between them is only the folder
# /updates. Whoever has taken over the app can write anything into it, so nothing in it is believed:
#   request.json   {"id": "<uuid>", "action": "update" or "backup", "version": "1.2.3", "at": "2026-12-25T10:00:00Z"}
#                  Read once, then deleted. "check_request" lets only this shape through, and "projectzero update" then
#                  installs nothing but a release that is there, is newer and has the right checksum.
#   status.json    how the job is going, for the page in the app
#   updater.json   that this service is there
# Files are written under a new name and then moved, so a link that somebody has put there leads nowhere.
#
# The job runs in a container of its own, because the update also replaces this one.
set -eu
umask 022

updates=/updates
home=${PZ_HOME:-/opt/projectzero}
now() { date -u +%Y-%m-%dT%H:%M:%SZ; }

# put <file>: what comes in, under that name in /updates
put() {
  new=$updates/.$1.$$.$(tr -dc 'a-z0-9' < /dev/urandom | head -c 12)
  # With -C the shell never opens a file or a link that is there already.
  (set -C; cat > "$new") && mv -fT "$new" "$updates/$1" || { rm -f "$new"; return 1; }
}

here_i_am() { jq -n --arg seen "$(now)" --arg version "${PZ_VERSION:-}" '{seen: $seen, version: $version}' | put updater.json; }

tell() { # <id> <action> <version> <state> <message>
  jq -n --arg id "$1" --arg action "$2" --arg version "$3" --arg from "${PZ_VERSION:-}" --arg state "$4" --arg at "$(now)" \
    --arg message "$5" \
    '{id: $id, action: $action, version: $version, from: $from, state: $state, step: "check", at: $at, message: $message}' |
    put status.json
}

# check_request: one request comes in, "<id> <action> <version>" goes out. Anything else ends with 1. A request that is
# older than 10 minutes is from before this service was started, and the app has given it up.
check_request() {
  jq -er --argjson now "${NOW:-$(date +%s)}" -s '
    def text($rule): type == "string" and test("\\A(?:" + $rule + ")\\z");
    select(length == 1) | .[0]
    | select(type == "object" and (keys - ["action", "at", "id", "version"] == []))
    | select(.id | text("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}"))
    | select(.at | text("[0-9]{4}(-[0-9]{2}){2}T[0-9]{2}(:[0-9]{2}){2}(\\.[0-9]{1,6})?(Z|\\+00:00)"))
    | select(((.at[0:19] + "Z") | fromdateiso8601) as $at | $at > $now - 600 and $at < $now + 60)
    | if .action == "backup" and (.version == null or .version == "" or (.version | text("[0-9]{1,5}(\\.[0-9]{1,5}){2}")))
      then "\(.id) backup"
      elif .action == "update" and (.version | text("(0|[1-9][0-9]{0,4})(\\.(0|[1-9][0-9]{0,4})){2}"))
      then "\(.id) update \(.version)"
      else empty end' 2>/dev/null
}

busy() {
  [ -n "$(docker ps --quiet --filter "name=^/$job\$")" ] || ! flock -n "$home/state/lock" true
}

# start_job <arguments of projectzero>: with the same folders as this container.
start_job() {
  docker rm -f "$job" >/dev/null 2>&1 || :
  docker run --detach --rm --init --name "$job" --volumes-from "$me" --workdir "$home" --log-driver json-file \
    --log-opt max-size=5m --cap-drop ALL --cap-add CHOWN --cap-add DAC_OVERRIDE --cap-add FOWNER \
    --security-opt no-new-privileges:true "$image" "$home/projectzero" "$@" >/dev/null
}

answer_request() {
  # Not a link and not a pipe, and no more of it than a request needs.
  if [ -f "$updates/request.json" ] && [ ! -L "$updates/request.json" ]; then
    asked=$(timeout 5 head -c 2000 "$updates/request.json" | tr -d '\000') || asked=
  else
    asked=
  fi
  rm -rf "$updates/request.json"
  if ! wanted=$(printf '%s' "$asked" | check_request); then
    echo "A request was refused, because it does not have the right form or is too old."
    # So that the page of whoever asked with an old clock does not wait for ever.
    id=$(printf '%s' "$asked" | jq -er 'select(.id | test("\\A[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\\z")).id' 2>/dev/null) || id=
    version=$(printf '%s' "$asked" | jq -er 'select(.version | test("\\A[0-9]{1,5}(\\.[0-9]{1,5}){2}\\z")).version' 2>/dev/null) || version=
    tell "$id" update "$version" failed "The request was refused, because it does not have the right form or is too old."
    return
  fi
  # The three parts have no space or other sign in them that means something to a shell.
  set -- $wanted
  echo "Request $1: $2 ${3:-}"
  tell "$1" "$2" "${3:-}" waiting "It starts in a moment."
  waiting=$*
  if [ "$2" = update ]; then
    start_job update "$3" --yes --request "$1"
  else
    start_job backup --request "$1"
  fi || tell "$1" "$2" "${3:-}" failed "The job could not be started. The log of the service updater says why."
}

# state/update.json is written by the command. The page gets the part that it needs.
publish() {
  [ -s "$home/state/update.json" ] || return 0
  # Without a request the page has nobody to tell it to.
  shown=$(jq -c '{id, action, version, from, state, step, at, message}' "$home/state/update.json" 2>/dev/null) || return 0
  [ "$shown" != "$(cat "$home/state/shown" 2>/dev/null)" ] || return 0
  printf '%s' "$shown" | put status.json && printf '%s' "$shown" > "$home/state/shown"
}

# The command can also end before it has written anything, for example because somebody restores a backup just then.
never_began() {
  [ -n "$waiting" ] || return 0
  # shellcheck disable=SC2086
  set -- $waiting
  waiting=
  [ "$(jq -r .id "$home/state/update.json" 2>/dev/null)" = "$1" ] ||
    tell "$1" "$2" "${3:-}" failed "The job could not begin. Look at \"projectzero status\" on the server."
}

# An update that was broken off, by a restart of the server for example, leaves the app closed. Nobody is there to go
# back, so this service does it.
repair() {
  [ "$(jq -r .state "$home/state/update.json" 2>/dev/null)" = running ] || return 0
  # What was being started just now has the lock in a moment.
  sleep 3
  ! busy || return 0
  [ "$(jq -r .state "$home/state/update.json" 2>/dev/null)" = running ] || return 0
  echo "The last job was broken off. Going back to where it began."
  start_job rollback --broken-off --yes || :
}

# What this service has written belongs to root. The person who uses the command on the server must be able to go on.
give_back() {
  owner=$(stat -c %u:%g "$home/.env") || return 0
  for each in state releases projectzero; do
    [ ! -e "$home/$each" ] || chown -Rh "$owner" "$home/$each"
  done
}

main() {
  # The id of this container, and what it was started from.
  me=$(hostname)
  image=$(docker inspect --format '{{.Image}}' "$me")
  job=$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' "$me")-update
  mkdir -p "$home/state"
  trap 'exit 0' TERM INT
  echo "Waiting for requests in $updates."
  turn=0 waiting='' worked=1
  while :; do
    [ $((turn % 15)) != 0 ] || here_i_am || :
    publish || :
    if busy; then
      worked=1
    else
      [ -z "$worked" ] || give_back || :
      worked=
      never_began || :
      [ ! -e "$updates/request.json" ] && [ ! -L "$updates/request.json" ] || answer_request || :
      repair || :
    fi
    turn=$((turn + 1))
    sleep 2
  done
}

case "${1:-}" in
  # For the tests: a request comes in, and what is left of it goes out.
  check-request) check_request ;;
  *) main ;;
esac
