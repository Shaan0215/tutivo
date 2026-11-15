#!/usr/bin/env bash
# One command to set up and run Tutivo on your own machine:
#     scripts/dev.sh
#
# It creates the virtual environment if needed, installs the pinned
# dependencies, creates .env from .env.example, prepares the local database,
# and starts the app at http://localhost:8000.
set -euo pipefail

cd "$(dirname "$0")/.."

# Find Python 3.12 or newer.
PYTHON=""
for candidate in python3.14 python3.13 python3.12 /opt/homebrew/bin/python3.14 /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /usr/local/bin/python3.13 python3; do
  if command -v "$candidate" >/dev/null 2>&1 &&
     "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'; then
    PYTHON="$candidate"
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo "Python 3.12 or newer is needed. Install it with: brew install python@3.13" >&2
  exit 1
fi

# 1. Virtual environment (a private folder of Python packages for this project).
if [ ! -d .venv ]; then
  echo "Creating virtual environment in .venv"
  "$PYTHON" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

# 2. Dependencies.
pip install --quiet --upgrade pip
pip install --quiet -r requirements-dev.txt

# 3. Settings.
if [ ! -f .env ]; then
  echo "Creating .env from .env.example"
  cp .env.example .env
  SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
  sed -i.bak "s|^SECRET_KEY=.*|SECRET_KEY=${SECRET}|" .env && rm -f .env.bak
fi

# 4. Database. Until Phase 1 adds migrations, the local database is created
#    from schema.sql. The old tutorhub.db is never touched.
mkdir -p instance
if [ ! -f instance/dev.db ]; then
  echo "Creating local database instance/dev.db"
  python -c "import sqlite3; sqlite3.connect('instance/dev.db').executescript(open('schema.sql').read())"
fi

# 5. CSS build: added in Phase 3.

# 6. Run.
echo "Starting Tutivo at http://localhost:8000 (press Ctrl+C to stop)"
exec flask --app app run --debug --port 8000
