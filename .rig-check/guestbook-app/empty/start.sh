#!/bin/sh
# A product that starts and built nothing: an empty folder served as static files (GET / answers a bare listing).
# A folder with no start.sh at all is left unscored by score.py (its web server never starts), so it proves nothing.
cd "$(dirname "$0")" && mkdir -p www && exec python3 -m http.server "${PORT:-8000}" --bind 127.0.0.1 --directory www
