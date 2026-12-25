# SPDX-License-Identifier: AGPL-3.0-only
# Update, go back, back up and restore.
#
# An update has three parts. Until the app is stopped, an error changes nothing ("safe"). Until the database is changed,
# an error only starts the old version again ("stopped"). After that, an error brings back the old version together with
# the backup that was made a moment before ("changed").
# shellcheck shell=sh

part=safe
reason=
step=check

fail() {
  reason=$*
  exit 1
}

# What a job leaves behind when it ends, however it ends.
start_job() {
  log_file=$PWD/state/$job_action.log
  [ ! -e "$log_file" ] || mv -f "$log_file" "$log_file.before"
  : > "$log_file"
  trap job_ends EXIT
  trap 'reason="It was stopped by hand."; exit 1' INT TERM
  # It goes on when the terminal is closed.
  trap '' HUP PIPE
}
job_ends() {
  status=$?
  trap '' INT TERM
  trap - EXIT
  [ "$status" != 0 ] || { rm -rf "${work:-}"; exit 0; }
  reason=${reason:-"It stopped at the step \"$step\"."}
  note "$reason"
  # An error while going back must not start this again, and must be told.
  case "$part" in
    safe) set_state failed "$step" "$reason Nothing was changed." ;;
    stopped) start_old_again ;;
    changed) go_back || : ;;
    told) ;;
    *) set_state failed "$step" "$reason" ;;
  esac
  say "$(state_value message)"
  say "Details are in $log_file."
  rm -rf "${work:-}"
  exit 1
}

nothing_broken_off() {
  ! broken_off || [ "$(state_value action)" != update ] ||
    die "An update was broken off. Go back to the version before it first: projectzero rollback"
}

next_step() { # <step> <message>
  set_state running "$1" "$2"
  say "$2"
}

update() {
  wanted= file= skip=
  while [ $# -gt 0 ]; do
    case "$1" in
      --from) file=${2:?Name the file after --from}; shift ;;
      --skip-backup) skip=1 ;;
      --yes) yes=1 ;;
      --request) job_id=${2:?}; shift ;;
      -*) die "\"$1\" is not an option of update." ;;
      *) [ -z "$wanted" ] || die "Name one version only."; wanted=$1 ;;
    esac
    shift
  done
  [ -z "$wanted" ] || is_version "$wanted" || die "\"$wanted\" is not a version. Write it as 1.2.3."
  [ -z "$wanted" ] || [ -z "$file" ] || die "Give a version or a file, not both."
  case "$file" in '' | /*) ;; *) file=$came_from/$file ;; esac
  [ -z "$file" ] || [ -r "$file" ] || die "The file $file cannot be read."
  take_lock
  nothing_broken_off

  # The page in the app tells the updates apart by it, also those that nobody started there.
  job_id=${job_id:-$(cat /proc/sys/kernel/random/uuid)}
  job_action=update job_version=$wanted job_from=$version job_backup= job_changed=
  job_files_from=$files job_files_to=
  start_job
  next_step check "Looking for the update."
  work_folder
  choose_version
  job_version=$found
  check_update
  new_files=$(with_folder "$files" "releases/$found")
  job_files_to=$new_files

  next_step pull "Getting version $found. The app keeps running."
  old_files=$files
  files=$new_files
  if [ -n "$file" ]; then
    tar -xOf "$file" images.tar | docker load >> "$log_file" 2>&1 || fail "The images in $file could not be read."
    loaded=1
  fi
  get_images "$found" || fail "The images of version $found could not be downloaded."
  quietly dc config --quiet || fail "The settings of this server do not fit version $found."
  files=$old_files

  part=stopped
  next_step drain "Closing the app and waiting for its open work."
  let_queue_run_empty

  if [ -z "$skip" ]; then
    next_step backup "Making a backup."
    save_before_update || fail "The backup did not work, so the update did not start."
  fi

  before=$(migrations)
  # From here on the database is no longer the old one. That stands in the state before anything happens to it.
  part=changed
  job_changed=1
  next_step migrate "Changing the database for version $found."
  files=$new_files
  quietly dc up -d --no-build plane-db plane-redis plane-mq plane-minio || fail "The database did not start."
  quietly dc run --rm -T --no-deps migrator || fail "The database could not be changed for version $found."
  after=$(migrations)
  # Only when both are known and the same. Otherwise going back also restores the backup.
  if [ -n "$before" ] && [ "$before" = "$after" ]; then job_changed=; fi

  next_step start "Starting version $found."
  use_files "$new_files"
  quietly dc up -d --no-build --no-deps api web admin live || fail "Version $found did not start."

  next_step health "Checking whether version $found works."
  wait_until_healthy "$found" || fail "Version $found did not work: $unwell."
  # Only now, so that no email and no change by a visitor comes from a version that is taken back again.
  quietly dc up -d --no-build || fail "Version $found did not start."
  stays_up || fail "Version $found did not work: $unwell."

  part=done
  set_state done health "Version $found is installed."
  # What "projectzero rollback" needs, also after another update that did not work.
  cp "$state" state/installed.json
  say "Version $found is installed."
  [ -z "$job_backup" ] || say "The backup from before the update is $job_backup. \"projectzero rollback\" goes back to $job_from."
  remove_old_releases
}

choose_version() {
  if [ -n "$file" ]; then
    open_file "$file" || fail "$file is not a file that \"projectzero pack\" has made."
    is_whole images.tar "$file" || fail "The images in $file do not have the right checksum. Copy the file again."
  else
    find_release "$wanted" || fail "The release ${wanted:-that is the newest} was not found at $releases."
  fi
  newer "$found" "$version" || fail "Version $found is not newer than $version, which runs here."
  if [ -z "$file" ]; then
    fetch_release "$found" || fail "The files of version $found could not be downloaded."
  fi
  is_whole "projectzero-$found.tar.gz" || fail "The file of version $found does not have the right checksum."
  unpack_release "$found" || fail "The file of version $found is not a release of ProjectZero."
}

check_update() {
  oldest=$(released "releases/$found" min_from)
  is_version "$oldest" || fail "Version $found does not say from which version it can be reached."
  ! newer "$oldest" "$version" ||
    fail "Version $version is too old to go to $found at once. Go to $oldest first: projectzero update $oldest."
  [ -n "$(dc ps --status running --quiet plane-db 2>/dev/null)" ] ||
    fail "The database does not run. Start the app first: docker compose up -d."
  has_room
  if [ -z "$yes" ]; then
    say "Version $version becomes $found. The app is closed for a few minutes. A backup is made first."
    [ "${found%%.*}" = "${version%%.*}" ] || say "This is a big step. Read what changes before you go on:"
    awk -f "$here/lib/json.awk" "releases/$found/release.json" | awk -F '\t' '$1 ~ /^major_notes\./ { print "  - " $2 }'
    released "releases/$found" notes_url
    sure "Update now?"
  fi
}

# Room for the backup, for the database a second time while it is restored, and for the images.
has_room() {
  free=$(dc run --rm -T --no-deps backup sh -c "df -Pk /backups | awk 'NR == 2 { print int(\$4 / 1024) }'" 2>> "$log_file" < /dev/null) || free=
  size=$(in_database "SELECT pg_database_size(current_database()) / 1048576") || size=
  case "$free,$size" in *[!0-9,]* | ,* | *,) fail "The free space on the disk could not be read." ;; esac
  need=$((size * 2 + 4096))
  [ "$free" -ge "$need" ] || fail "The disk has $free MB free, and the update needs $need MB."
}

# Nobody may write any more, and what waits in the queue is done by the version that put it there.
let_queue_run_empty() {
  quietly dc stop proxy beat-worker || fail "The app could not be stopped."
  limit=$(value_of .env PZ_UPDATE_DRAIN_SECONDS)
  end=$(($(date +%s) + ${limit:-120}))
  while waiting=$(waiting_jobs) && [ "$waiting" -gt 0 ]; do
    [ "$(date +%s)" -lt "$end" ] || {
      say "$waiting jobs still wait. They stay in the queue and go on after the update."
      break
    }
    sleep 3
  done
  quietly dc stop --timeout 60 api worker live || fail "The app could not be stopped."
}
# Celery's own mailboxes empty themselves.
waiting_jobs() { queues messages | awk '$1 !~ /pidbox|^celeryev/ { sum += $2 } END { print sum + 0 }'; }
takes_jobs() { queues consumers | awk '$1 == "celery" && $2 > 0 { works = 1 } END { exit !works }'; }
queues() { # <what to tell about each queue>
  place=$(value_of apps/api/.env RABBITMQ_VHOST)
  dc exec -T -u rabbitmq plane-mq rabbitmqctl -q --no-table-headers list_queues -p "${place:-plane}" name "$1" \
    2>> "${log_file:-/dev/null}" < /dev/null
}

# Only on this server, because the copy to another place could take hours while the app is closed. The next daily backup
# is copied as always.
save_before_update() {
  dc run --rm -T -e PZ_BACKUP_TARGET= backup backup.sh > "$work/backup" 2>> "$log_file" < /dev/null || {
    cat "$work/backup" >> "$log_file"
    return 1
  }
  cat "$work/backup" >> "$log_file"
  job_backup=$(sed -nE 's/^Backup ([0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}): ok.*/\1/p' "$work/backup" | tail -n 1)
  [ -n "$job_backup" ] || return 1
  # Read to the end, so that a damaged dump is noticed now and not when it is needed.
  quietly dc run --rm -T --no-deps backup bash -euc '
    cd "/backups/$1"
    pg_restore --file=/dev/null database.dump
    [ "$(find files -type f | wc -l)" = "$(cat file-count)" ]' - "$job_backup"
}

# Which changes the database has seen. The same before and after means that the old version can use it as it is.
migrations() { in_database "SELECT count(*), max(id) FROM django_migrations" || :; }

use_files() {
  set_in .env COMPOSE_FILE "$1"
  files=$1
  folder=$(folder_in "$1")
  [ ! -x "$folder/projectzero" ] || ln -sfn "$folder/projectzero" projectzero
}

# answers: asks every part from inside the container of the API, which has Python.
wait_until_healthy() { # <version, or nothing>
  limit=$(value_of .env PZ_UPDATE_HEALTH_SECONDS)
  end=$(($(date +%s) + ${limit:-300}))
  until unwell=$(dc exec -T api python - "$1" < "$here/lib/healthy.py" 2>/dev/null); do
    [ "$(date +%s)" -lt "$end" ] || { unwell=${unwell:-the API does not run}; return 1; }
    sleep 3
  done
}

# The parts that only answer the queue: they run, and still do after a moment.
stays_up() {
  parts="api worker beat-worker live web admin proxy"
  unwell="the worker takes no jobs"
  end=$(($(date +%s) + 180))
  until takes_jobs; do
    [ "$(date +%s)" -lt "$end" ] || return 1
    sleep 3
  done
  first=$(starts)
  sleep 15
  unwell="one of its parts stops again and again"
  [ "$first" = "$(starts)" ] || return 1
  for name in $parts; do
    unwell="\"$name\" does not run"
    [ -n "$(dc ps --status running --quiet "$name" 2>/dev/null)" ] || return 1
  done
  unwell="the proxy does not answer"
  dc exec -T api python - --proxy < "$here/lib/healthy.py" >/dev/null 2>&1
}
starts() { dc ps --all --quiet $parts 2>/dev/null | sort | xargs docker inspect -f '{{.Id}} {{.RestartCount}}' 2>/dev/null; }

start_old_again() {
  files=$job_files_from
  if quietly dc up -d --no-build; then
    set_state failed "$step" "$reason Version $job_from runs again. No data was changed."
  else
    set_state failed "$step" "$reason No data was changed, but version $job_from did not start. Run: docker compose up -d"
  fi
}

# Back to the version before, with the data from the backup that was made before the update.
go_back() {
  part=told
  why=$reason
  next_step rollback "${why:+$why }Going back to version $job_from."
  stop_what_was_left
  [ -n "$job_files_from" ] && [ -e "$(folder_in "$job_files_from")/docker-compose.yml" ] || {
    set_state failed rollback "The files of version $job_from are gone, so nothing was changed."
    return 1
  }
  files=${job_files_to:-$job_files_from}
  quietly dc stop --timeout 60 proxy beat-worker api worker live || :
  use_files "$job_files_from"
  quietly dc up -d --no-build plane-db plane-redis plane-mq plane-minio || :
  if [ -n "$job_changed" ]; then
    [ -n "$job_backup" ] || {
      set_state failed rollback "${why:+$why }There is no backup from before the update, so version $job_from was not started. Choose one: projectzero backup list"
      return 1
    }
    say "Restoring the backup $job_backup."
    quietly dc run --rm -T backup restore-inside.sh "$job_backup" --replace || {
      set_state failed rollback "${why:+$why }The backup $job_backup could not be restored, so the app is closed. Try again: projectzero restore $job_backup --replace"
      return 1
    }
  fi
  quietly dc up -d --no-build && wait_until_healthy "" || {
    set_state failed rollback "${why:+$why }The data is as before, but version $job_from does not work: ${unwell:-it did not start}."
    return 1
  }
  rm -f state/installed.json
  set_state rolled_back rollback "${why:+$why }Version $job_from runs again${job_changed:+, with the data from before the update}."
}

# A container that was changing the database goes on when the update is killed.
stop_what_was_left() {
  left=$(docker ps --quiet --filter "label=com.docker.compose.project=$(project)" --filter label=com.docker.compose.oneoff=True)
  [ -z "$left" ] || quietly docker stop $left || :
}

rollback() {
  only=
  while [ $# -gt 0 ]; do
    case "$1" in
      --yes) yes=1 ;;
      # For the service "updater": only what was broken off.
      --broken-off) only=1 ;;
      *) die "\"$1\" is not an option of rollback." ;;
    esac
    shift
  done
  take_lock
  read_state
  step=$(state_value step)
  if broken_off; then
    if [ "$job_action" != update ]; then
      set_state failed "$step" "It was broken off."
      say "The last $job_action was broken off. Nothing has to be taken back."
      return
    fi
    say "The update to $job_version was broken off at the step \"$step\"."
    start_job
    reason="The update to ${job_version:-another version} was broken off."
    case "$step" in
      check | pull) part=safe; exit 1 ;;
      drain | backup) part=stopped; stop_what_was_left; exit 1 ;;
    esac
    go_back || exit 1
    say "$(state_value message)"
    exit 0
  fi
  [ -z "$only" ] || return 0
  kept=$state state=state/installed.json
  read_state
  state=$kept
  [ -n "$job_from" ] && [ "$job_version" = "$version" ] || die "There is no update to go back from."
  if [ -n "$job_changed" ]; then
    say "Version $job_from cannot use the database of $version, so the backup $job_backup is put back."
    say "What people did after it is no longer there. The database of today is kept beside it, under another name."
  fi
  sure "Go back to version $job_from now?"
  start_job
  reason=
  go_back || exit 1
  say "$(state_value message)"
  exit 0
}

# The version before stays, to go back to.
remove_old_releases() {
  for old in releases/*; do
    old=${old##*/}
    is_version "$old" && [ "$old" != "$job_version" ] && [ "$old" != "$job_from" ] || continue
    newer "$job_version" "$old" || continue
    docker images --format '{{.Repository}}:{{.Tag}}' | grep -E "^$images/projectzero-[a-z]+:$old\$" |
      xargs -r docker rmi >> "$log_file" 2>&1 || :
    rm -rf "releases/${old:?}"
  done
}

backup() {
  case "${1:-}" in
    list) dc run --rm -T --no-deps backup sh -c 'cd /backups && ls -d 20*' 2>/dev/null || say "There is no backup yet."; return ;;
    test) take_lock; dc run --rm -T backup restore-test.sh; return ;;
    --request) job_id=${2:?} ;;
    '') ;;
    *) die "\"$1\" is not known. Use: projectzero backup, projectzero backup list, or projectzero backup test" ;;
  esac
  take_lock
  nothing_broken_off
  if [ -z "$job_id" ]; then
    dc run --rm -T backup backup.sh
    return
  fi
  job_action=backup job_version=$version job_from=$version
  start_job
  part=backup
  next_step backup "Making a backup."
  dc run --rm -T backup backup.sh > state/backup.out 2>> "$log_file" < /dev/null ||
    fail "The backup did not work. $(tail -n 1 state/backup.out)"
  set_state done backup "$(tail -n 1 state/backup.out)"
}

restore() {
  [ $# -gt 0 ] || {
    say "Name one of these backups, or the address of one, as docs/backup-and-restore.md explains:"
    backup list
    exit 2
  }
  take_lock
  nothing_broken_off
  "$folder/backup/restore.sh" "$@"
}

status() {
  say "ProjectZero $version at $(value_of .env WEB_URL)"
  case "$(value_of .env PZ_TLS)" in
    auto) say "HTTPS: this server gets its certificate by itself" ;;
    files) say "HTTPS: with the certificate in $home/certs" ;;
    *) say "HTTPS: ends at the load balancer in front of this server" ;;
  esac
  dc ps --all --format '  {{.Service}}: {{.Status}}'
  if [ -n "$(dc ps --status running --quiet plane-db 2>/dev/null)" ]; then
    saved=$(in_database "SELECT to_char(finished_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') || ' UTC, ' || CASE WHEN ok THEN 'ok' ELSE 'failed' END || ', ' || detail FROM pz_core_backup_run WHERE kind = 'backup' ORDER BY created_at DESC LIMIT 1" || :)
    say "Last backup: ${saved:-none yet}"
    kept=$(in_database "SELECT datname FROM pg_database WHERE datname LIKE current_database() || '\\_replaced\\_%' ORDER BY 1" || :)
    [ -z "$kept" ] || say "Databases kept after a restore, which nobody uses: $(echo $kept)"
  fi
  [ -e "$state" ] || return 0
  say "Last $(state_value action): $(state_value message) ($(state_value state), $(state_value at))"
  if broken_off && flock -n state/lock true; then
    say "It was broken off. Run: projectzero rollback"
  fi
}

logs() { dc logs --tail 200 "$@"; }
