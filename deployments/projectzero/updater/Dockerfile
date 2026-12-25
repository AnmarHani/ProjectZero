# SPDX-License-Identifier: AGPL-3.0-only
# Docker's own tool with Compose, and what the command projectzero needs. See updater.sh.
FROM docker:29.10.1-cli
RUN apk add --no-cache curl jq tar
COPY --chmod=755 updater.sh /usr/local/bin/
ENTRYPOINT []
CMD ["updater.sh"]
