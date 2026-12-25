# SPDX-License-Identifier: AGPL-3.0-only
# Finds a release, checks it and puts it into the folder "releases".
# shellcheck shell=sh

# A folder for what is downloaded, on the disk of the server.
work_folder() {
  work=$PWD/state/work
  rm -rf "$work"
  mkdir -p "$work"
}

releases_url() {
  url=$(value_of .env PZ_RELEASES_URL)
  printf '%s\n' "${url:-https://api.github.com/repos/AnmarHani/ProjectZero/releases/latest}"
}

# download <address> <file> <what it is>: the token goes only to the server that is asked for releases, and never on a
# command line, where every account could read it.
download() {
  printf '%s\n' "$1" | grep -qxE 'https?://[A-Za-z0-9._~:/?#@!&()*+,;=%-]+' || return 1
  protocol='=https'
  case "$releases" in http://*) protocol='=http,https' ;; esac
  token=$(value_of .env PZ_RELEASES_TOKEN)
  site=$(printf '%s' "$releases" | cut -d/ -f1-3)
  {
    printf 'url = "%s"\noutput = "%s"\nheader = "Accept: %s"\n' "$1" "$2" "$3"
    case "$1" in "$site"/*) [ -z "$token" ] || printf 'header = "Authorization: Bearer %s"\n' "$token" ;; esac
    # The same way out as the app.
    way_out=$(value_of apps/api/.env PZ_OUTBOUND_PROXY)
    [ -z "$way_out" ] || printf 'proxy = "%s"\n' "$way_out"
  } | quietly_curl
}
quietly_curl() {
  curl --config - --fail --silent --show-error --location --proto "$protocol" --proto-redir "$protocol" \
    --connect-timeout 20 --max-time 900 --max-filesize 100000000 --retry 2 2>> "${log_file:-/dev/stderr}"
}

release_value() { awk -F '\t' -v name="$1" '$1 == name { print $2; exit }' "$work/release.txt"; }

# find_release [version]: asks for the newest release, or for this one. Sets "found".
find_release() {
  command -v curl >/dev/null || die "The program curl is missing. Install it, or update from a file with --from."
  releases=$(releases_url)
  address=$releases
  [ -z "${1:-}" ] || address=${releases%/latest}/tags/v$1
  download "$address" "$work/found.json" application/vnd.github+json &&
    awk -f "$here/lib/json.awk" "$work/found.json" > "$work/release.txt" 2>/dev/null || return 1
  found=$(release_value tag_name)
  found=${found#v}
  is_version "$found" && [ "${1:-$found}" = "$found" ] &&
    [ "$(release_value draft)" != true ] && [ "$(release_value prerelease)" != true ]
}

# fetch_release <version>: the files of the release that was found, into the work folder.
fetch_release() {
  for asset in SHA256SUMS "projectzero-$1.tar.gz"; do
    at=$(awk -F '\t' -v name="$asset" '$1 ~ /^assets\.[0-9]+\.name$/ && $2 == name { sub(/name$/, "", $1); print $1; exit }' \
      "$work/release.txt")
    [ -n "$at" ] || return 1
    address=$(release_value "${at}url")
    [ -n "$address" ] || address=$(release_value "${at}browser_download_url")
    download "$address" "$work/$asset" application/octet-stream || return 1
  done
}

# is_whole <file name> [where its content comes from]: compares it with the list of checksums beside it.
is_whole() {
  expected=$(awk -v name="$1" 'NF == 2 && ($2 == name || $2 == "*" name) { print $1; exit }' "$work/SHA256SUMS")
  printf '%s\n' "$expected" | grep -qxE '[0-9a-f]{64}' || return 1
  if [ $# = 1 ]; then sum=$(sha256sum < "$work/$1"); else sum=$(tar -xOf "$2" "$1" | sha256sum); fi
  [ "${sum%% *}" = "$expected" ]
}

# open_file <file>: the same from a file that "projectzero pack" has made. Sets "found".
open_file() {
  tar -tf "$1" > "$work/list" 2>/dev/null || return 1
  found=$(sed -nE 's/^projectzero-([0-9.]+)\.tar\.gz$/\1/p' "$work/list" | head -n 1)
  is_version "$found" && [ "$(sort "$work/list" | tr '\n' ' ')" = "$(
    printf '%s\n' SHA256SUMS images.tar "projectzero-$found.tar.gz" | sort | tr '\n' ' ')" ] || return 1
  tar -xOf "$1" SHA256SUMS > "$work/SHA256SUMS" && tar -xOf "$1" "projectzero-$found.tar.gz" > "$work/projectzero-$found.tar.gz"
}

# unpack_release <version>: from the work folder into releases/<version>.
unpack_release() {
  archive=$work/projectzero-$1.tar.gz
  tar -tzf "$archive" > "$work/list" || return 1
  # Everything lies in one folder, and nothing leads out of it.
  ! grep -qvE "^projectzero-$1/" "$work/list" && ! grep -qE '(^|/)\.\.(/|$)' "$work/list" || return 1
  tar -xzf "$archive" -C "$work" --no-same-owner || return 1
  [ "$(released "$work/projectzero-$1" version)" = "$1" ] || return 1
  # The proxy reads its settings under an account that is not the owner of these files.
  chmod -R u=rwX,go=rX "$work/projectzero-$1"
  mkdir -p releases
  chmod 755 releases
  rm -rf "releases/$1"
  mv "$work/projectzero-$1" "releases/$1"
}

# released <folder of a release> <name>: a value of its release.json.
released() { awk -f "$here/lib/json.awk" "$1/release.json" | awk -F '\t' -v name="$2" '$1 == name { print $2; exit }'; }

# get_images <version>: every image that the version in "files" needs. Ours are taken by the checksum in release.json,
# never by a name alone, and always from the one place that PZ_IMAGES names.
get_images() {
  dc config --images > "$work/images" 2>> "$log_file" || return 1
  sort -u "$work/images" > "$work/needed"
  sign_in_to_registry
  while read -r image; do
    case "$image" in
      "$images"/projectzero-*:"$1")
        name=${image#"$images"/projectzero-}
        name=${name%:*}
        digest=$(image_digest "releases/$1" "$name") || {
          say "The release does not say which image \"$name\" is."
          return 1
        }
        # An image from a file has the name already, one that was downloaded before as well.
        [ -n "${loaded:-}" ] && docker image inspect "$image" >/dev/null 2>&1 && continue
        note "Getting $images/projectzero-$name@$digest"
        pull "$images/projectzero-$name@$digest" && quietly docker tag "$images/projectzero-$name@$digest" "$image" ||
          return 1
        ;;
      # By its name alone nobody knows what it is, not even when it is on this server already.
      "$images"/projectzero-*)
        say "The files of version $1 name an image of another version, $image."
        return 1
        ;;
      *) docker image inspect "$image" >/dev/null 2>&1 || pull "$image" || return 1 ;;
    esac
  done < "$work/needed"
}

# image_digest <folder of a release> <name>: refuses an image from another place than ours.
image_digest() {
  written=$(released "$1" "images.$2")
  digest=${written#ghcr.io/anmarhani/projectzero-"$2"@}
  printf '%s\n' "$digest" | grep -xE 'sha256:[0-9a-f]{64}'
}

pull() { quietly docker ${registry_config:+--config "$registry_config"} pull "$1"; }

# While the releases are private, so are the images, and the same token opens both.
registry_config=
sign_in_to_registry() {
  token=$(value_of .env PZ_RELEASES_TOKEN)
  [ -n "$token" ] || return 0
  registry_config=$work/docker
  mkdir -p "$registry_config"
  printf '%s' "$token" | docker --config "$registry_config" login "${images%%/*}" -u projectzero --password-stdin \
    >> "$log_file" 2>&1 || registry_config=
}

look_for_update() {
  work_folder
  trap 'rm -rf "$work"' EXIT
  find_release || die "No release could be found at $releases. Check the connection of this server."
  if newer "$found" "$version"; then
    say "Version $found is there. This server has $version."
    say "What is new: $(release_value html_url)"
    say "To install it: projectzero update"
  else
    say "This server has the newest version, $version."
  fi
}

# pack [version] <file>: runs on any computer with the internet, and needs no server there.
pack() {
  wanted=
  if [ $# = 2 ]; then wanted=$1; shift; fi
  [ $# = 1 ] || die "Name the file to write, for example: projectzero pack projectzero-offline.tar"
  [ -z "$wanted" ] || is_version "$wanted" || die "\"$wanted\" is not a version. Write it as 1.2.3."
  case "$1" in /*) target=$1 ;; *) target=$PWD/$1 ;; esac
  [ ! -e "$target" ] || die "$target is there already."
  need_docker
  place=$(mktemp -d "$(dirname "$target")/.projectzero.XXXXXX")
  trap 'rm -rf "$place"' EXIT
  settings=
  case "$here" in */deployments/projectzero | */releases/*) settings=$here/../../.env ;; esac
  if [ -n "$settings" ] && [ -r "$settings" ]; then cp "$settings" "$place/.env"; else : > "$place/.env"; fi
  cd "$place"
  mkdir -p state apps/api apps/live
  : > apps/api/.env
  : > apps/live/.env
  images=$(value_of .env PZ_IMAGES)
  images=${images:-ghcr.io/anmarhani}
  log_file=$place/state/log
  work_folder
  find_release "$wanted" || die "The release ${wanted:-that is the newest} was not found at $releases."
  fetch_release "$found" || die "The files of version $found could not be downloaded."
  is_whole "projectzero-$found.tar.gz" || die "The downloaded file does not have the checksum of the release."
  unpack_release "$found" || die "The downloaded file is not a release of ProjectZero."
  files=releases/$found/docker-compose.yml
  # With made-up settings, because only the names of the images matter.
  for name in WEB_URL TRUSTED_PROXIES VALKEY_PASSWORD VALKEY_LIVE_PASSWORD; do set_in .env "$name" x; done
  set_in .env PZ_TLS proxy
  set_in .env COMPOSE_PROFILES updater
  say "Getting the images of version $found. This can take a while."
  get_images "$found" || { tail -n 5 "$log_file" >&2; die "The images could not be downloaded."; }
  xargs docker save -o "$work/images.tar" < "$work/needed"
  (cd "$work" && sha256sum images.tar >> SHA256SUMS)
  tar -cf "$work/whole" -C "$work" SHA256SUMS "projectzero-$found.tar.gz" images.tar
  mv "$work/whole" "$target"
  chmod 644 "$target"
  say "Version $found is in $target. Bring the file to the server and run there: projectzero update --from ${target##*/}"
}
