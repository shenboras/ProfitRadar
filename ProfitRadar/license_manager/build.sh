#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
stage=$(mktemp -d /private/tmp/nexvora-manager.XXXXXXXX)
name="Nexvora License Manager"
.build-env/bin/python -m PyInstaller --windowed --onedir --name "$name" \
  --osx-bundle-identifier com.nexvora.licensemanager --specpath "$stage" \
  --paths "$PWD" --distpath "$stage/dist" --workpath "$stage/build" license_manager/gui.py
app="$stage/dist/$name.app"
codesign --force --deep -s - "$app"
codesign --verify --strict --deep "$app"
mkdir -p dist/manager
ditto -c -k --keepParent "$app" "dist/manager/$name.zip"
unzip -tq "dist/manager/$name.zip"
echo "$app"
