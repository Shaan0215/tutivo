#!/usr/bin/env bash
# One command to set up and run Tutivo on your own machine:
#     scripts/dev.sh          (this computer only)
#     scripts/dev.sh --lan    (phones on the same Wi-Fi, for hallway tests)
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

# 4. Database: apply any new migrations (creates instance/dev.db the first
#    time). The old tutorhub.db is never touched.
flask --app app db upgrade

# 5. Build the stylesheet (downloads the pinned Tailwind the first time).
scripts/build_css.sh

# 6. Run. For live CSS changes, also run scripts/build_css.sh --watch in another window.
if [ "${1:-}" = "--lan" ]; then
  # For hallway tests: phones on the same Wi-Fi can open the app.
  # Debug mode stays off here, so the debugger is never reachable from the network.
  IP=$(ipconfig getifaddr en0 2>/dev/null || hostname -I 2>/dev/null | cut -d' ' -f1 || echo "this-computer")
  echo "Starting Tutivo for phones on this Wi-Fi: http://${IP}:8000 (press Ctrl+C to stop)"
  echo "Only use demo or test accounts. Anyone on this Wi-Fi can open it while it runs."
  exec flask --app app run --no-debug --host 0.0.0.0 --port 8000
fi
echo "Starting Tutivo at http://localhost:8000 (press Ctrl+C to stop)"
exec flask --app app run --debug --port 8000
