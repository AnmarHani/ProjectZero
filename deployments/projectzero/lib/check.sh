# SPDX-License-Identifier: AGPL-3.0-only
# "projectzero config check" looks for mistakes in the settings files. It changes nothing and shows no password.
# shellcheck shell=sh

wrong() { mistakes=$((mistakes + 1)); say "wrong    $*"; }
warn() { say "warning  $*"; }

config_check() {
  mistakes=0
  for each in .env apps/api/.env apps/live/.env; do
    [ -r "$each" ] || { wrong "$each is missing. Run prepare.sh, or get it from your secret store."; return 1; }
  done
  check_names
  check_same
  check_address
  check_https
  check_backups
  check_updater
  dc config --quiet 2> state/config-check || wrong "Docker Compose cannot use the settings: $(tail -n 1 state/config-check)"
  rm -f state/config-check
  [ "$mistakes" = 0 ] || { say "Repair what is wrong, then try again."; return 1; }
  say "The settings are fine."
}

# The catalogue settings.json names every setting and the file it belongs into.
check_names() {
  awk -f "$here/lib/json.awk" "$here/settings.json" | awk -F '\t' '
    $1 ~ /^settings\.[0-9]+\./ {
      split($1, path, ".")
      if (path[3] == "name") { name = $2; required = "" }
      if (path[3] == "required" && $2 == "true") required = "required"
      if (path[3] == "files") print name "\t" $2 "\t" required
    }
    $1 ~ /^not_for_you\./ { sub(/^not_for_you\./, "", $1); print $1 "\tany\t" }' > state/known-settings
  while IFS='	' read -r name file must; do
    [ "$file" != any ] && [ "$must" = required ] || continue
    [ -n "$(value_of "$file" "$name")" ] || wrong "$name in $file is empty."
  done < state/known-settings
  for each in .env apps/api/.env apps/live/.env; do
    sed -nE 's/^([A-Za-z_][A-Za-z0-9_]*)=.*/\1/p' "$each" | sort -u | while read -r name; do
      place=$(awk -F '\t' -v name="$name" -v file="$each" '
        $1 == name { place = $2; if ($2 == file || $2 == "any") here = 1 }
        END { print here ? "here" : place }' state/known-settings)
      case "$place" in
        here) ;;
        '') warn "$name in $each is not a setting of ProjectZero. Is it a typing mistake?" ;;
        # The example files have some in both, which does no harm while they agree.
        *) [ "$(value_of "$each" "$name")" = "$(value_of "$place" "$name")" ] ||
          warn "$name does nothing in $each. It belongs into $place." ;;
      esac
    done
  done
  rm -f state/known-settings
}

check_same() {
  for name in POSTGRES_PASSWORD RABBITMQ_PASSWORD AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY; do
    [ "$(value_of .env "$name")" = "$(value_of apps/api/.env "$name")" ] ||
      wrong "$name is not the same in .env and apps/api/.env."
  done
  [ "$(value_of apps/api/.env LIVE_SERVER_SECRET_KEY)" = "$(value_of apps/live/.env LIVE_SERVER_SECRET_KEY)" ] ||
    wrong "LIVE_SERVER_SECRET_KEY is not the same in apps/api/.env and apps/live/.env."
  for pair in "VALKEY_PASSWORD apps/api/.env" "VALKEY_LIVE_PASSWORD apps/live/.env"; do
    password=$(value_of .env "${pair% *}")
    case "$(value_of "${pair#* }" REDIS_URL)" in
      *":$password@"*) ;;
      *) wrong "REDIS_URL in ${pair#* } does not have the password that ${pair% *} in .env names." ;;
    esac
  done
}

check_address() {
  address=$(value_of .env WEB_URL)
  mode=$(value_of .env PZ_TLS)
  mode=${mode:-proxy}
  printf '%s\n' "$address" | grep -qxE 'https?://[A-Za-z0-9.-]+(:[0-9]+)?' ||
    wrong "WEB_URL in .env must look like https://desk.example.com, without a slash at the end."
  for name in WEB_URL CORS_ALLOWED_ORIGINS; do
    [ "$(value_of apps/api/.env "$name")" = "$address" ] ||
      warn "$name in apps/api/.env is another address than WEB_URL in .env. \"projectzero domain\" writes all of them."
  done
}

check_https() {
  is_mode "$mode" || { wrong "PZ_TLS must be proxy, auto or files."; return; }
  trusted=$(value_of .env TRUSTED_PROXIES)
  is_address "$trusted" ||
    wrong "TRUSTED_PROXIES must be the address of your load balancer. With everybody in it, anybody can pretend to be another computer."
  if [ "$mode" = proxy ]; then
    case "$address,$trusted" in https://*,127.0.0.1/32)
      warn "TRUSTED_PROXIES names no load balancer, so all visitors count as one and soon cannot sign in." ;;
    esac
    return
  fi
  fits_https "$address" "$mode" || wrong "With PZ_TLS=$mode, WEB_URL must be https:// and a name, without a port."
  [ "$trusted" = 127.0.0.1/32 ] || warn "With PZ_TLS=$mode nobody stands in front, so TRUSTED_PROXIES should be 127.0.0.1/32."
  [ "$(value_of .env LISTEN_HTTP_PORT)" = 80 ] || warn "LISTEN_HTTP_PORT is not 80, so http:// does not lead to https://."
  name=${address#https://}
  if [ "$mode" = auto ]; then
    ! command -v getent >/dev/null || getent ahosts "$name" >/dev/null ||
      warn "This server cannot look up $name. The certificate comes only when that name leads to this server."
    return
  fi
  for each in certs/fullchain.pem certs/privkey.pem; do
    [ -s "$each" ] || { wrong "$home/$each is missing."; return; }
  done
  command -v openssl >/dev/null || return 0
  [ "$(openssl x509 -in certs/fullchain.pem -noout -pubkey 2>/dev/null)" = "$(openssl pkey -in certs/privkey.pem -pubout 2>/dev/null)" ] ||
    wrong "The key in certs/privkey.pem does not belong to the certificate in certs/fullchain.pem."
  openssl x509 -in certs/fullchain.pem -noout -checkhost "$name" 2>/dev/null | grep -q 'does match' ||
    wrong "The certificate in certs/fullchain.pem is not for $name."
  openssl x509 -in certs/fullchain.pem -noout -checkend 1209600 >/dev/null 2>&1 ||
    warn "The certificate in certs/fullchain.pem ends in less than 14 days."
}

check_backups() {
  [ -n "$(value_of .env PZ_BACKUP_TARGET)" ] || warn "PZ_BACKUP_TARGET is empty, so the backups are lost together with this server."
  [ -n "$(value_of .env PZ_BACKUP_KEY)" ] || warn "PZ_BACKUP_KEY is empty, so a copy off this server can be read by whoever finds it."
}

check_updater() {
  profiles=,$(value_of .env COMPOSE_PROFILES),
  switched=$(value_of .env PZ_UPDATER)
  case "$profiles,${switched:-0}" in
    *,updater,*,1 | *,0) ;;
    *) wrong "PZ_UPDATER and COMPOSE_PROFILES do not fit together. Use: projectzero updater on, or off." ;;
  esac
  case "$profiles" in
    *,updater,*) [ "$(value_of .env PZ_HOME)" = "$home" ] || wrong "PZ_HOME in .env must be $home." ;;
  esac
}
