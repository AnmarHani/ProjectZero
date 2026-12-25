#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Stands for the page with the releases: test/releases.py <address> <folder>

The folder has one folder for each version, with the files that release/bundle.py has made. "latest" names the newest.
Prints the address with its port as soon as it answers.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FOLDER = Path(sys.argv[2])


class Releases(BaseHTTPRequestHandler):
    def do_GET(self):
        place = f"http://{self.headers['Host']}"
        parts = self.path.strip("/").split("/")
        version = (FOLDER / "latest").read_text().strip() if parts[-1] == "latest" else parts[-1].removeprefix("v")
        if parts[0] == "files":
            content = (FOLDER / parts[1] / parts[2]).read_bytes()
        elif (FOLDER / version).is_dir():
            files = [file.name for file in sorted((FOLDER / version).iterdir())]
            assets = [{"url": f"{place}/files/{version}/{name}", "name": name} for name in files]
            told = {"tag_name": f"v{version}", "draft": False, "prerelease": False, "assets": assets}
            content = json.dumps(
                told | {"html_url": f"{place}/notes", "body": 'With "quotes"\n{and brackets]'}
            ).encode()
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *_):
        pass


server = ThreadingHTTPServer((sys.argv[1], 0), Releases)
print(f"http://{sys.argv[1]}:{server.server_port}/releases/latest", flush=True)
server.serve_forever()
