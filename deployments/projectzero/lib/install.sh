# SPDX-License-Identifier: AGPL-3.0-only
# Set up a server from an unpacked release, and change its address, its HTTPS and its updater.
# shellcheck shell=sh

# ask <question> <answer if nothing is typed>: sets "answer". Without a terminal that answer counts.
ask() {
  answer=$2
  [ -z "$yes" ] && [ -t 0 ] || return 0
  printf '%s%s: ' "$1" "${2:+ [$2]}"
  read -r answer || answer=
  answer=${answer:-$2}
}

install() {
  target= name= mode= balancer= email= with_updater= file= more=
  while [ $# -gt 0 ]; do
    case "$1" in
      --yes) yes=1 ;;
      --updater) with_updater=1 ;;
      --dir | --domain | --https | --balancer | --email | --from | --set)
        [ $# -gt 1 ] || die "$1 needs a value."
        case "$1" in
          --dir) target=$2 ;;
          --domain) name=$2 ;;
          --https) mode=$2 ;;
          --balancer) balancer=$2 ;;
          --email) email=$2 ;;
          --from) file=$2 ;;
          --set)
            printf '%s\n' "$2" | grep -qE '^[A-Z][A-Z0-9_]*=' || die "Write --set as NAME=value."
            more="$more$2
"
            ;;
        esac
        shift
        ;;
      *) die "\"$1\" is not an option of install." ;;
    esac
    shift
  done
  [ -e "$here/release.json" ] ||
    die "This works from an unpacked release. In a copy of the source code, use deployments/projectzero/prepare.sh."
  version=$(released "$here" version)
  need_docker
  [ -z "$file" ] || file=$(readlink -f "$file")
  ask "Folder for the server" "${target:-/opt/projectzero}"
  target=$answer
  case "$target" in /*) ;; *) target=$PWD/$target ;; esac
  mkdir -p "$target" 2>/dev/null && [ -w "$target" ] || die "The folder $target cannot be written. Run this command with sudo."
  chmod 755 "$target"
  cd "$target"
  home=$(pwd -P)
  mkdir -p state
  state=state/update.json
  folder=releases/$version
  files=$folder/docker-compose.yml
  log_file=$home/state/install.log
  take_lock
  if [ ! -e .env ]; then
    is_free
    ask_for_address
    settings_of_new_server
  elif [ -e state/not-installed ]; then
    say "The settings are there already. Going on with them."
  else
    die "There is a server in $home already. To update it, run: $home/projectzero update"
  fi
  needs_certificate
  bring_up
}

# A second server would find the database of the first, with other passwords.
is_free() {
  others=$(ls -A | grep -vxE 'state|certs' || :)
  [ -z "$others" ] || die "The folder $home is not empty. Choose another one with --dir."
  project=$(printf '%s' "$more" | sed -n 's/^COMPOSE_PROJECT_NAME=//p' | tail -n 1)
  project=${project:-${COMPOSE_PROJECT_NAME:-projectzero}}
  ! docker volume inspect "${project}_pgdata" >/dev/null 2>&1 ||
    die "This computer has the data of a ProjectZero server already, in the volume ${project}_pgdata. Nothing was installed."
}

ask_for_address() {
  ask "Address that people open, such as desk.example.com" "$name"
  name=${answer#https://}
  is_name "${name%/}" || die "\"$name\" is not a name such as desk.example.com. Give it with --domain."
  name=${name%/}
  [ -n "$mode" ] || ask_who_ends_https ""
  is_mode "$mode" || die "Say who ends HTTPS, with --https auto, --https files or --https proxy."
  if [ "$mode" = proxy ]; then
    ask "Address of the load balancer, such as 10.0.0.5" "$balancer"
    balancer=$answer
    is_address "$balancer" || die "Give the address of the load balancer with --balancer, for example 10.0.0.5."
  fi
}

ask_who_ends_https() { # <answer if nothing is typed>
  [ -n "$yes" ] || [ ! -t 0 ] || cat <<'TEXT'
Who ends HTTPS?
  auto    this server gets a free certificate from Let's Encrypt. It needs the ports 80 and 443 open to the internet
  files   this server, with a certificate that you have
  proxy   a load balancer in front of this server
TEXT
  ask "auto, files or proxy" "$1"
  mode=$answer
}

settings_of_new_server() {
  rm -rf "$folder"
  mkdir -p releases
  cp -R "$here" "$folder"
  chmod 755 releases
  chmod -R u=rwX,go=rX "$folder"
  : > state/not-installed
  PZ_INSTALL=1 "$folder/prepare.sh" --https "$mode" "https://$name" ${balancer:+"$balancer"} || exit 1
  [ -z "$email" ] || set_in .env CERT_EMAIL "$email"
  printf '%s' "$more" | while IFS= read -r pair; do
    set_in .env "${pair%%=*}" "${pair#*=}"
  done
}

needs_certificate() {
  [ "$(value_of .env PZ_TLS)" = files ] || return 0
  mkdir -p certs
  [ -s certs/fullchain.pem ] && [ -s certs/privkey.pem ] || {
    say "Put your certificate into $home/certs, as fullchain.pem and privkey.pem. Then run the same command again."
    exit 1
  }
}

bring_up() {
  images=$(value_of .env PZ_IMAGES)
  images=${images:-ghcr.io/anmarhani}
  work_folder
  trap 'rm -rf "$work"' EXIT
  ln -sfn "$folder/projectzero" projectzero
  [ -z "$with_updater" ] || updater_settings on
  if [ -n "$file" ]; then
    open_file "$file" && [ "$found" = "$version" ] || die "$file is not a file for version $version."
    is_whole images.tar "$file" || die "The images in $file do not have the right checksum. Copy the file again."
    say "Reading the images from the file."
    tar -xOf "$file" images.tar | docker load >> "$log_file" 2>&1 || die "The images in $file could not be read."
    loaded=1
  else
    say "Getting the images of version $version. This can take a while."
  fi
  get_images "$version" || die "The images could not be downloaded. Details are in $log_file. Run the same command again."
  say "Creating the database and starting ProjectZero $version. The first time takes some minutes."
  # The limit further down is for the start alone, because nobody knows how long the database takes on a slow computer.
  quietly dc run --rm -T migrator && quietly dc up -d --no-build || {
    tail -n 5 "$log_file" >&2
    die "It did not start. When the reason is gone, run the same command again."
  }
  wait_until_healthy "$version" || die "It started, but $unwell. Look at: projectzero logs"
  rm -f state/not-installed
  [ ! -w /usr/local/bin ] || [ -e /usr/local/bin/projectzero ] || [ "$(id -u)" != 0 ] ||
    ln -s "$home/projectzero" /usr/local/bin/projectzero
  cat <<TEXT

ProjectZero runs. Keep a copy of two lines in a safe place, away from the backups: SECRET_KEY from
$home/apps/api/.env and PZ_BACKUP_KEY from $home/.env.
TEXT
  dc exec -T api python manage.py pz_setup_code 2>/dev/null < /dev/null || :
  [ "$(value_of .env PZ_TLS)" != auto ] || wait_for_certificate "$(value_of .env WEB_URL | cut -d/ -f3)"
}

domain() {
  name= mode= balancer= email= undo=
  old_address=$(value_of .env WEB_URL) old_mode=$(value_of .env PZ_TLS)
  while [ $# -gt 0 ]; do
    case "$1" in
      --yes) yes=1 ;;
      --undo) undo=1 ;;
      --https | --balancer | --email)
        [ $# -gt 1 ] || die "$1 needs a value."
        case "$1" in --https) mode=$2 ;; --balancer) balancer=$2 ;; --email) email=$2 ;; esac
        shift
        ;;
      -*) die "\"$1\" is not an option of domain." ;;
      *) name=$1 ;;
    esac
    shift
  done
  if [ -n "$undo" ]; then
    [ -e state/settings-before/.env ] || die "There is no change of the address to take back."
    take_lock
    settings_before
    dc up -d --no-build && wait_until_healthy "" || die "The old settings are back, but the app does not answer yet. Look at: projectzero logs"
    say "The address is $(value_of .env WEB_URL) again."
    return
  fi
  if [ -z "$name$mode$balancer$email" ]; then
    say "The address is $old_address. HTTPS: ${old_mode:-proxy}"
    [ -t 0 ] || return 0
    ask "New address" "${old_address#https://}"
    name=$answer
    ask_who_ends_https "${old_mode:-proxy}"
    if [ "$mode" = proxy ]; then
      ask "Address of the load balancer in front of this server" "$(value_of .env TRUSTED_PROXIES)"
      balancer=$answer
    fi
  fi
  mode=${mode:-${old_mode:-proxy}}
  is_mode "$mode" || die "Say who ends HTTPS, with --https auto, --https files or --https proxy."
  case "$name" in
    '') address=$old_address ;;
    http://* | https://*) address=${name%/} ;;
    *) address=https://$name ;;
  esac
  printf '%s\n' "$address" | grep -qxE 'https?://[A-Za-z0-9.-]+(:[0-9]+)?' && fits_https "$address" "$mode" ||
    die "\"$address\" cannot be used. Give a name such as desk.example.com, without a port."
  if [ "$mode" = proxy ]; then
    [ -n "$balancer" ] || [ "${old_mode:-proxy}" != proxy ] || balancer=$(value_of .env TRUSTED_PROXIES)
    # In an office network without HTTPS nothing has to stand in front.
    [ -n "$balancer" ] || case "$address" in http://*) balancer=127.0.0.1/32 ;; esac
    is_address "$balancer" || die "Name the load balancer in front of this server with --balancer, for example 10.0.0.5."
  elif [ -n "$balancer" ]; then
    die "With HTTPS on this server there is no load balancer to name."
  fi
  if [ "$mode" = files ]; then
    [ -s certs/fullchain.pem ] && [ -s certs/privkey.pem ] ||
      die "Put your certificate into $home/certs first, as fullchain.pem and privkey.pem."
  fi
  if [ "$mode" = auto ] && command -v getent >/dev/null && ! getent ahosts "${address#https://}" >/dev/null; then
    say "Warning: this server cannot look up ${address#https://}. No certificate comes before the name leads here."
  fi
  sure "The address becomes $address, and everybody has to open that one. Go on?"
  take_lock
  nothing_broken_off
  keep_settings
  write_address "$address" "$mode" "$balancer"
  [ -z "$email" ] || set_in .env CERT_EMAIL "$email"
  # On a computer where it was tried first, the port stood in the address.
  case "$old_address" in
    http://*:"$(value_of .env LISTEN_HTTP_PORT)")
      port=$(printf '%s\n' "$address" | sed -n 's,^http://[^:]*:\([0-9]*\)$,\1,p')
      set_in .env LISTEN_HTTP_PORT "${port:-80}"
      ;;
  esac
  # Our own proxy answers, or everything is as it was.
  dc up -d --no-build && wait_until_healthy "" && stays_up || {
    settings_before
    dc up -d --no-build && wait_until_healthy "" || :
    die "It did not work with the new address, so the old one is back. Look at: projectzero logs proxy"
  }
  say "The address is $address now. Sign-in with Google and others needs the new address in their settings, too."
  [ "$mode" != auto ] || wait_for_certificate "${address#https://}"
}

keep_settings() {
  rm -rf state/settings-before
  mkdir -p state/settings-before/apps/api state/settings-before/apps/live
  for each in .env apps/api/.env apps/live/.env; do cp -p "$each" "state/settings-before/$each"; done
}
settings_before() {
  for each in .env apps/api/.env apps/live/.env; do
    cp -p "state/settings-before/$each" "$each.new"
    mv -f "$each.new" "$each"
  done
}

wait_for_certificate() {
  end=$(($(date +%s) + 120))
  until dc exec -T proxy sh -c 'ls /data/caddy/certificates/*/"$1"/"$1".crt' - "$1" >/dev/null 2>&1 < /dev/null; do
    [ "$(date +%s)" -lt "$end" ] || {
      say "No certificate has come yet. The name must lead to this server, and the ports 80 and 443 must be open."
      say "The proxy keeps trying: projectzero logs proxy. To go back to the address before: projectzero domain --undo"
      return 0
    }
    sleep 3
  done
  say "The certificate is there."
}

# The variable for Docker, which starts the service, and the one for the app, which shows the button.
updater_settings() {
  rest=$(value_of .env COMPOSE_PROFILES | tr ',' '\n' | grep -vx updater | paste -s -d , - || :)
  if [ "$1" = on ]; then
    set_in .env PZ_HOME "$home"
    set_in .env PZ_UPDATER 1
    set_in .env COMPOSE_PROFILES "${rest:+$rest,}updater"
  else
    set_in .env PZ_UPDATER 0
    set_in .env COMPOSE_PROFILES "$rest"
  fi
}

updater() {
  [ "${2:-}" != --yes ] || yes=1
  case "${1:-}" in
    on)
      say "Admins can then start an update and a backup in the app. A small service does it, which has the rights of Docker on this server."
      sure "Switch it on?"
      take_lock
      log_file=$home/state/updater.log
      updater_settings on
      case "$folder" in
        releases/*)
          work_folder
          trap 'rm -rf "$work"' EXIT
          get_images "$version" || { updater_settings off; die "The image of the updater could not be downloaded."; }
          ;;
        *) dc build updater ;;
      esac
      dc up -d --no-build
      ;;
    off)
      take_lock
      dc rm --stop --force updater || :
      updater_settings off
      dc up -d --no-build
      ;;
    *) die "Use: projectzero updater on, or projectzero updater off" ;;
  esac
  say "The updater is ${1}."
}
