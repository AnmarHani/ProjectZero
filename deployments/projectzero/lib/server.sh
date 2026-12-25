# SPDX-License-Identifier: AGPL-3.0-only
# What every command needs: the folder of the server, Docker, the lock and the state of an update.
# shellcheck shell=sh

log_file=

# To the terminal and into the log. An update goes on when the terminal is closed.
say() {
  printf '%s\n' "$*" 2>/dev/null || :
  note "$*"
}
note() { [ -z "$log_file" ] || printf '%s %s\n' "$(now)" "$*" >> "$log_file"; }
die() {
  printf '%s\n' "$*" >&2 || :
  note "$*"
  exit 1
}
now() { date -u +%Y-%m-%dT%H:%M:%SZ; }
# Runs something and keeps what it says in the log.
quietly() { "$@" >> "${log_file:-/dev/null}" 2>&1 < /dev/null; }

# sure <question>: only a person at a terminal is asked. Everybody else says --yes.
yes=
sure() {
  [ -z "$yes" ] || return 0
  [ -t 0 ] || die "$1 Nobody is there to answer, so nothing was done. Add --yes to go on."
  printf '%s [y/N] ' "$1"
  read -r answer || answer=
  case "$answer" in
    y | Y | yes | YES) ;;
    *) reason="Nobody said yes."; [ -n "$log_file" ] || say "Nothing was changed."; exit 1 ;;
  esac
}

is_version() {
  [ "$(printf '%s' "$1" | wc -l)" = 0 ] &&
    printf '%s\n' "$1" | grep -qxE '(0|[1-9][0-9]{0,4})(\.(0|[1-9][0-9]{0,4})){2}'
}
# newer <version> <than this one>
newer() {
  printf '%s %s\n' "$1" "$2" | tr . ' ' | awk '{
    for (i = 1; i <= 3; i++) if ($i != $(i + 3)) exit !($i + 0 > $(i + 3) + 0)
    exit 1 }'
}

# The folder of the server is two above this command: beside "releases/1.0.0" or "deployments/projectzero".
open_server() {
  case "$here" in
    */deployments/projectzero) ;;
    *) case "$here" in */releases/*) is_version "${here##*/}" ;; *) false ;; esac ||
      die "This is a release that is not installed yet. Run: sudo $0 install" ;;
  esac
  # A file that is named after a command is meant from there.
  came_from=${PZ_CAME_FROM:-$PWD}
  cd "$here/../.."
  home=$(pwd -P)
  [ -e .env ] || die "There are no settings in $home. Make them with $here/prepare.sh first."
  [ -r .env ] && [ -w .env ] || die "Run this command with sudo, because the settings belong to another account."
  need_docker
  files=$(value_of .env COMPOSE_FILE)
  [ -n "$files" ] || files=deployments/projectzero/docker-compose.yml
  folder=$(folder_in "$files")
  [ -n "$folder" ] || die "COMPOSE_FILE in $home/.env does not name the docker-compose.yml of ProjectZero."
  # The command of the version that runs.
  [ "$home/$folder" = "$here" ] || [ ! -x "$folder/projectzero" ] ||
    PZ_CAME_FROM=$came_from exec "$home/$folder/projectzero" "$@"
  version=$(version_in "$folder")
  [ -e projectzero ] || ln -s "$folder/projectzero" projectzero 2>/dev/null || :
  images=$(value_of .env PZ_IMAGES)
  images=${images:-ghcr.io/anmarhani}
  mkdir -p state
  state=state/update.json
}

need_docker() {
  command -v docker >/dev/null || die "Docker is missing. https://docs.docker.com/engine/install explains how to install it."
  docker info >/dev/null 2>&1 || die "Docker does not answer. Start it, or run this command with sudo."
  # Older ones do not know everything that is written in docker-compose.yml.
  compose=$(docker compose version --short 2>/dev/null | sed 's/^v//; s/[^0-9.].*//')
  is_version "${compose:-0}" && ! newer 2.26.1 "$compose" || die "Docker Compose 2.26.1 or newer is needed."
}

# folder_in <COMPOSE_FILE>: somebody can have added files of their own to it.
folder_in() {
  printf '%s\n' "$1" | tr ':' '\n' |
    sed -nE 's,^((releases/[0-9]+\.[0-9]+\.[0-9]+|deployments/projectzero))/docker-compose\.yml$,\1,p' | head -n 1
}
# with_folder <COMPOSE_FILE> <folder>: the same with the docker-compose.yml of another version.
with_folder() {
  printf '%s\n' "$1" | awk -v old="$(folder_in "$1")/docker-compose.yml" -v new="$2/docker-compose.yml" '{
    count = split($0, part, ":")
    for (i = 1; i <= count; i++) printf "%s%s", (i > 1 ? ":" : ""), (part[i] == old ? new : part[i])
    print "" }'
}
version_in() { case "$1" in releases/*) echo "${1##*/}" ;; *) head -n 1 VERSION 2>/dev/null || echo 0.0.0 ;; esac; }

# Docker Compose for the version in "files", whatever the shell has set.
dc() { env COMPOSE_FILE="$files" docker compose --env-file .env "$@"; }
project() { dc config 2>/dev/null | sed -n 's/^name: //p'; }
in_database() {
  dc exec -T plane-db sh -c 'psql -XAt -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "$1"' - "$1" < /dev/null 2>> "${log_file:-/dev/null}"
}

# One at a time. The lock goes away with the process that holds it, however that ends.
take_lock() {
  command -v flock >/dev/null || die "The program flock is missing. It is part of the package util-linux."
  exec 9>> state/lock
  flock -n 9 || die "An update, a backup or a restore is running already. \"projectzero status\" shows how far it is."
}

# state/update.json. The service "updater" shows it in the app.
job_id= job_action= job_version= job_from= job_files_from= job_files_to= job_backup= job_changed=
quoted() { printf '%s' "$1" | tr -d '\000-\037' | sed 's/[\\"]/\\&/g'; }
set_state() { # <state> <step> <message>
  step=$2
  {
    printf '{\n'
    for pair in "id=$job_id" "action=$job_action" "version=$job_version" "from=$job_from" "state=$1" "step=$2" \
      "at=$(now)" "message=$3" "backup=$job_backup" "files_from=$job_files_from" "files_to=$job_files_to"; do
      printf '  "%s": "%s",\n' "${pair%%=*}" "$(quoted "${pair#*=}")"
    done
    printf '  "database_changed": "%s"\n}\n' "$job_changed"
  } > "$state.new"
  mv -f "$state.new" "$state"
}
state_value() { # <name>
  [ ! -e "$state" ] || awk -f "$here/lib/json.awk" "$state" | awk -F '\t' -v name="$1" '$1 == name { print $2 }' |
    sed 's/\\\(["\\]\)/\1/g'
}
read_state() {
  job_id=$(state_value id) job_action=$(state_value action) job_version=$(state_value version)
  job_from=$(state_value from) job_backup=$(state_value backup) job_changed=$(state_value database_changed)
  job_files_from=$(state_value files_from) job_files_to=$(state_value files_to)
}
# With the lock in hand, nobody else can be at work. So what still says "running" was broken off.
broken_off() { [ "$(state_value state)" = running ]; }
