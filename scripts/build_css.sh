#!/usr/bin/env bash
# Build the stylesheet: app/static/src/app.css -> app/static/dist/app.css
#
#     scripts/build_css.sh           build once (minified)
#     scripts/build_css.sh --watch   rebuild on every change while you work
#
# Downloads the pinned Tailwind standalone program into bin/ the first time,
# and checks its SHA-256 fingerprint so a changed or broken download is refused.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="v4.3.3"
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) ASSET="tailwindcss-macos-arm64"; SHA="cdf646702987a743464dff4d9c60fd4480d1c1e73dd819a9a67f1078815dce9d" ;;
  Darwin-x86_64) ASSET="tailwindcss-macos-x64"; SHA="7922e0953f2110c05976e3bf58f14e643d90427575e766b7d433f5f80cbee7e1" ;;
  Linux-x86_64) ASSET="tailwindcss-linux-x64"; SHA="dc61b3ac6b8c9ca874c0cc4c57b2409791a64c5540404ca5f5367360babc313a" ;;
  *) echo "No pinned Tailwind build for $(uname -s)-$(uname -m)." >&2; exit 1 ;;
esac

BIN="bin/tailwindcss-${VERSION}"
if [ ! -x "$BIN" ]; then
  mkdir -p bin
  echo "Downloading Tailwind ${VERSION}"
  curl -sSLf -o "${BIN}.download" \
    "https://github.com/tailwindlabs/tailwindcss/releases/download/${VERSION}/${ASSET}"
  if command -v sha256sum >/dev/null 2>&1; then
    ACTUAL=$(sha256sum "${BIN}.download" | cut -d' ' -f1)
  else
    ACTUAL=$(shasum -a 256 "${BIN}.download" | cut -d' ' -f1)
  fi
  if [ "$ACTUAL" != "$SHA" ]; then
    rm -f "${BIN}.download"
    echo "Tailwind download didn't match its pinned fingerprint. Refusing to use it." >&2
    exit 1
  fi
  mv "${BIN}.download" "$BIN"
  chmod +x "$BIN"
fi

if [ "${1:-}" = "--watch" ]; then
  exec "$BIN" -i app/static/src/app.css -o app/static/dist/app.css --watch
fi
"$BIN" -i app/static/src/app.css -o app/static/dist/app.css --minify
