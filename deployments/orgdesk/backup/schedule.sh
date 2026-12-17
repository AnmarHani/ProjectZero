#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Run backup.sh once a day at OD_BACKUP_HOUR, in UTC. A backup that was missed or could not be made is tried again
# at the next full hour.
. /usr/local/bin/common.sh

[[ ${OD_BACKUP_HOUR:-} =~ ^([01]?[0-9]|2[0-3])$ ]] || die "OD_BACKUP_HOUR must be an hour from 0 to 23."
hour=$((10#$OD_BACKUP_HOUR))
echo "A backup is made every day at $hour:00 UTC."

while :; do
  now=$(date +%s)
  sleep $((3600 - now % 3600))

  now=$(date +%s)
  this_hour=$((now % 86400 / 3600))
  [ "$this_hour" -ge "$hour" ] || now=$((now - 86400))
  due=$(date -u -d "@$now" +%Y-%m-%d)_$(printf '%02d0000' "$hour")
  newest=$(dated_folders | tail -1)
  newest=${newest##*/}
  # A new server has no backup yet. It waits for the hour, so that a restore can come first.
  if [[ $newest < $due && (-n $newest || $this_hour = "$hour") ]]; then
    backup.sh || true
  elif [[ ${OD_BACKUP_TARGET:-} = /* ]]; then
    # Docker starts the container again, and only a new start sees a share that was mounted in the meantime.
    off_server "$OD_BACKUP_TARGET" >/dev/null
  fi
done
