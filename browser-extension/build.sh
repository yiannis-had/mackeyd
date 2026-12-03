#!/bin/bash
# Builds the extension for both browsers into dist/:
#   dist/chrome/          load in chrome://extensions (Developer mode → Load unpacked)
#   dist/mac-nav.xpi      Firefox: see README (unsigned; regular Firefox needs it signed)
set -euo pipefail
cd "$(dirname "$0")"
rm -rf dist && mkdir -p dist/chrome dist/firefox
for d in chrome firefox; do
  cp src/* dist/$d/
  mkdir -p dist/$d/icons && cp icons/icon*.png dist/$d/icons/
  cp manifest.$d.json dist/$d/manifest.json
done
python3 - <<'PY'
import os, zipfile
os.chdir('dist/firefox')
with zipfile.ZipFile('../mac-nav.xpi', 'w', zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk('.'):
        for f in files:
            z.write(os.path.join(root, f), os.path.relpath(os.path.join(root, f)))
PY
rm -rf dist/firefox
echo "Built: $(pwd)/dist/chrome and $(pwd)/dist/mac-nav.xpi"
