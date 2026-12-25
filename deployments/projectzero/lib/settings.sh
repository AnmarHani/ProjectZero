# SPDX-License-Identifier: AGPL-3.0-only
# Reads and writes the settings files. For prepare.sh and the command projectzero.
# shellcheck shell=sh

secret() { LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c "$1"; }

# set_in <file> <name> <value>: replaces the line of the name, or adds one. The file is complete at every moment, and
# keeps its owner and its rights.
set_in() {
  case "$3" in
    *[\"\$\\\`]* | *"
"*) echo "The value of $2 may not have a quote, a dollar sign, a backslash or a line break in it." >&2; return 1 ;;
  esac
  cp -p "$1" "$1.new"
  VALUE=$3 awk -v name="$2" '
    index($0, name "=") == 1 { if (!done++) print name "=\"" ENVIRON["VALUE"] "\""; next }
    { print }
    END { if (!done) print name "=\"" ENVIRON["VALUE"] "\"" }' "$1" > "$1.new"
  mv -f "$1.new" "$1"
}

# value_of <file> <name>: what the file says, or nothing.
value_of() {
  awk -v name="$2" '
    index($0, name "=") == 1 { found = substr($0, length(name) + 2) }
    END {
      mark = substr(found, 1, 1)
      if (mark == "\"" || mark == "\047") { found = substr(found, 2); sub(mark ".*", "", found) }
      else { sub(/[ \t]+#.*/, "", found); sub(/[ \t\r]+$/, "", found) }
      print found
    }' "$1"
}

is_address() { # Addresses of computers and ranges, separated by spaces, but never everybody.
  case "$1" in '' | *[!0-9a-fA-F.:/\ ]* | */0 | */0\ *) return 1 ;; esac
}

is_mode() { case "$1" in proxy | auto | files) ;; *) return 1 ;; esac; }

is_name() { # desk.example.com
  [ "${#1}" -le 253 ] && [ "$(printf '%s' "$1" | wc -l)" = 0 ] &&
    printf '%s\n' "$1" | grep -qxE '([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z][A-Za-z0-9-]*[A-Za-z0-9]'
}

# fits_https <address> <mode>: HTTPS that ends on this server needs a plain name, without a port.
fits_https() {
  [ "$2" = proxy ] || { [ "${1#https://}" != "$1" ] && is_name "${1#https://}"; }
}

# write_address <address> <mode> <load balancer or nothing>: in all three files, from the folder they are in.
write_address() {
  set_in .env WEB_URL "$1"
  set_in .env PZ_TLS "$2"
  # Without a load balancer nobody else is believed.
  set_in .env TRUSTED_PROXIES "${3:-127.0.0.1/32}"
  set_in apps/api/.env WEB_URL "$1"
  set_in apps/api/.env CORS_ALLOWED_ORIGINS "$1"
  set_in apps/live/.env WEB_BASE_URL "$1"
  set_in apps/live/.env LIVE_BASE_URL "$1"
}
