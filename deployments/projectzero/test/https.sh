#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Try HTTPS on the server itself, with a certificate authority of its own in place of Let's Encrypt. About a minute.
#   deployments/projectzero/test/https.sh
# It starts only the proxy, and needs its image, projectzero-proxy. It opens two ports on this computer, 18608 and 18609.
set -euo pipefail
source=$(cd "$(dirname "$0")/../../.." && pwd)
project=${PZ_TEST_PROJECT:-projectzero-test-https}
image=${PZ_TEST_IMAGES:-projectzero}-proxy
http=${PZ_TEST_PORT:-18608}
https=$((http + 1))
subnet=${STACK_SUBNET:-172.30.173.0/24}
unset COMPOSE_FILE COMPOSE_PROJECT_NAME STACK_SUBNET
work=$(mktemp -d "${TMPDIR:-/tmp}/$project.XXXXXX")
name=desk.example.com

clean_up() {
  docker ps -aq --filter "label=com.docker.compose.project=$project" | xargs -r docker rm -fv >/dev/null 2>&1 || true
  docker volume ls -q --filter "label=com.docker.compose.project=$project" | xargs -r docker volume rm >/dev/null 2>&1 || true
  docker network ls -q --filter "label=com.docker.compose.project=$project" | xargs -r docker network rm >/dev/null 2>&1 || true
  docker rmi "$project-proxy" >/dev/null 2>&1 || true
  rm -rf "${work:?}"
}
trap clean_up EXIT

failures=0
check() { # <what is expected> <command that is true when it holds>
  if "${@:2}"; then echo "ok    $1"; else
    echo "WRONG $1"
    failures=$((failures + 1))
  fi
}

server=$work/server
new_server() { # <way of HTTPS>
  rm -rf "$server"
  mkdir -p "$server/deployments" "$server/apps/proxy" "$server/apps/api" "$server/apps/live"
  cp -r "$source/deployments/projectzero" "$server/deployments/"
  cp "$source/docker-compose.yml" "$source/.env.example" "$source/VERSION" "$server/"
  cp "$source/apps/proxy/Caddyfile.projectzero" "$server/apps/proxy/"
  for app in api live; do cp "$source/apps/$app/.env.example" "$server/apps/$app/"; done
  PZ_INSTALL=1 "$server/deployments/projectzero/prepare.sh" --https "$1" "https://$name"
  sed -i "/^LISTEN_HTTPS\{0,1\}_PORT=/d; /^STACK_SUBNET=/d" "$server/.env"
  cat >>"$server/.env" <<TEXT
COMPOSE_PROJECT_NAME=$project
LISTEN_HTTP_PORT=127.0.0.1:$http
LISTEN_HTTPS_PORT=127.0.0.1:$https
STACK_SUBNET=$subnet
CERT_ACME_CA=https://ca.internal/acme/local/directory
TEXT
  sed -i "s|^\(COMPOSE_FILE=.*\)\"$|\1:test.yml\"|" "$server/.env"
  cp "$work/test.yml" "$server/"
}
dc() { (cd "$server" && docker compose "$@"); }
start() { # The proxy only when the authority answers, because it waits a minute before it asks a second time.
  for part in authority proxy; do
    dc up -d --no-build --no-deps --wait "$part" >"$work/started" 2>&1 || { cat "$work/started"; exit 1; }
  done
}
certificate() { # The one that visitors get.
  openssl s_client -connect "127.0.0.1:$https" -servername "$name" </dev/null 2>/dev/null | openssl x509 -noout "$@" 2>/dev/null
}
comes() { # <who has signed it>
  for _ in $(seq 40); do
    [[ "$(certificate -issuer)" = *"$1"* ]] && return
    sleep 1
  done
  return 1
}
get() { curl -sk --resolve "$name:$https:127.0.0.1" --resolve "$name:$http:127.0.0.1" "$@"; }
same_for_visitors() {
  check "port 80 leads to HTTPS" test "$(get -o /dev/null -w '%{http_code} %{redirect_url}' "http://$name:$http/a?b=c")" = "308 https://$name/a?b=c"
  check "the browser is told to stay with HTTPS" grep -qi '^strict-transport-security: max-age=31536000' <(get -D - -o /dev/null "https://$name:$https/")
  # The stand-in for the web app answers with the address that it was told.
  told=$(get "https://$name:$https/")
  check "a visitor is known by the address of the connection" grep -qE '^[0-9.]+$' <<<"$told"
  check "one who names another address is not believed" test "$(get -H 'X-Forwarded-For: 6.6.6.6' -H 'X-Real-IP: 6.6.6.6' "https://$name:$https/")" = "$told"
}

# The authority, and what stands in for the web app.
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 2 -subj "/CN=Made-up root" \
  -addext "subjectAltName=DNS:ca.internal" -keyout "$work/ca.key" -out "$work/ca.pem" 2>/dev/null
chmod 755 "$work" && chmod 644 "$work/ca.key"
cat >"$work/authority" <<'TEXT'
{
	auto_https disable_redirects
}
https://ca.internal {
	tls /ca.pem /ca.key
	acme_server
}
:3000 {
	respond "{http.request.header.X-Forwarded-For}"
}
TEXT
cat >"$work/test.yml" <<TEXT
services:
  proxy:
    # In place of the real name, which leads to the server from everywhere.
    networks: { default: { aliases: [$name] } }
    environment: { SSL_CERT_FILE: /ca.pem }
    volumes: ["$work/ca.pem:/ca.pem:ro"]
  authority:
    image: $image
    networks: { default: { aliases: [ca.internal, web] } }
    healthcheck: { test: curl -fsS https://ca.internal/acme/local/directory --cacert /ca.pem, interval: 1s, retries: 30 }
    volumes: ["$work/authority:/etc/caddy/Caddyfile:ro", "$work/ca.pem:/ca.pem:ro", "$work/ca.key:/ca.key:ro"]
TEXT
docker tag "$image" "$project-proxy"

echo "== auto"
new_server auto
start
check "the server gets a certificate by itself" comes "Caddy Local Authority"
check "it is for the name of the server" grep -q "$name" <(certificate -ext subjectAltName)
same_for_visitors
first=$(certificate -fingerprint)
dc rm -sf proxy >/dev/null 2>&1
start
sleep 3
check "the certificate is kept when the proxy is replaced" test "$(certificate -fingerprint)" = "$first"
dc down --volumes >/dev/null 2>&1

echo "== files"
make_certificate() { # <name> <days>
  openssl req -x509 -newkey rsa:2048 -nodes -days "$2" -subj "/CN=Made by hand" -addext "subjectAltName=DNS:$1" \
    -keyout "$server/certs/privkey.pem" -out "$server/certs/fullchain.pem" 2>/dev/null
  chmod 600 "$server/certs/privkey.pem"
}
new_server files
config() { "$server/deployments/projectzero/projectzero" config check >"$work/said" 2>&1; }
finds() { ! config && grep -q "$1" "$work/said"; }
mkdir -p "$server/certs"
check "a missing certificate is found" finds "fullchain.pem is missing"
make_certificate other.example.com 90
check "one for another name is found" finds "is not for $name"
make_certificate "$name" 90
openssl genrsa -out "$server/certs/privkey.pem" 2>/dev/null
check "a key that does not belong to it is found" finds "does not belong to the certificate"
make_certificate "$name" 5
check "one that ends soon is found" grep -q "less than 14 days" <(config; cat "$work/said")
make_certificate "$name" 90
check "a good one is fine" config
start
check "visitors get this certificate" comes "Made by hand"
same_for_visitors
first=$(certificate -fingerprint)
make_certificate "$name" 90
dc restart proxy >/dev/null 2>&1
sleep 3
check "a new one is used after a restart" test "$(certificate -fingerprint)" != "$first"
check "it asks no authority for one" test -z "$(dc exec -T proxy sh -c 'ls /data/caddy/certificates 2>/dev/null' </dev/null)"

[ "$failures" = 0 ] && echo "All checks hold." || echo "$failures checks do not hold."
exit "$((failures > 0))"
