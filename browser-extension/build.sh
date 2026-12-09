#!/bin/bash
# Builds the extension into dist/. With no argument it builds both.
#   ./build.sh chrome     dist/chrome/ to Load unpacked in chrome://extensions,
#                         and dist/mac-nav-chrome.zip to attach to a GitHub release
#   ./build.sh firefox    dist/mac-nav.xpi to upload to addons.mozilla.org; attach
#                         the signed file it gives back to the GitHub release
set -euo pipefail
cd "$(dirname "$0")"
[ $# -gt 0 ] || set -- chrome firefox

stage() {  # copies the files for browser $1 into dist/$1
  rm -rf "dist/$1" && mkdir -p "dist/$1/icons"
  cp src/* "dist/$1/" && cp icons/icon*.png "dist/$1/icons/"
  cp "manifest.$1.json" "dist/$1/manifest.json"
}

zipdir() {  # zips the contents of dist/$1 into dist/$2
  rm -f "dist/$2"
  python3 - "$1" "$2" <<'PY'
import os, sys, zipfile
src, out = sys.argv[1:]
os.chdir(os.path.join('dist', src))
with zipfile.ZipFile(os.path.join('..', out), 'w', zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk('.'):
        for f in files:
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p))
PY
}

for target in "$@"; do
  case "$target" in
    chrome)
      stage chrome
      zipdir chrome mac-nav-chrome.zip
      echo "Built: $(pwd)/dist/chrome and $(pwd)/dist/mac-nav-chrome.zip" ;;
    firefox)
      stage firefox
      zipdir firefox mac-nav.xpi
      rm -rf dist/firefox
      echo "Built: $(pwd)/dist/mac-nav.xpi" ;;
    *)
      echo "usage: $0 [chrome] [firefox]" >&2; exit 1 ;;
  esac
done
