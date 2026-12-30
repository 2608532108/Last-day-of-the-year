#!/usr/bin/env bash
set -euo pipefail
dir="${DIAL_SDK:-/tmp/sdk}"
mkdir -p "$dir"
cd "$dir"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
function fetch_tool() {
  local file="$1" hash="$2" url="$3"
  if echo "$hash  $file" | sha256sum -c --status 2>/dev/null; then return; fi
  curl -fsSL --retry 3 "$url" -o "$tmp/download"
  if [[ "$url" == *.aar ]]; then
    unzip -p "$tmp/download" classes.jar > "$tmp/$file"
  else
    mv "$tmp/download" "$tmp/$file"
  fi
  echo "$hash  $tmp/$file" | sha256sum -c -
  mv "$tmp/$file" "$file"
}
google=https://dl.google.com/dl/android/maven2/com/google/android
release=https://github.com/google/watchface/releases/download/latest
fetch_tool push.jar 04dc20a0994df3eaebf025e107f7589c147b2ce8a2c628745e01a5c0a63fe4dd "$google/wearable/watchface/validator/validator-push-cli/1.1.0-alpha01/validator-push-cli-1.1.0-alpha01.jar"
fetch_tool wearable.jar 9413de84ac591a6b0841f51b281deffaadfd5f23e02b5a7568fe7d28eebda41f "$google/support/wearable/2.9.0/wearable-2.9.0.aar"
fetch_tool wear-sdk.jar b4b87c0bd9887b280642f410e32ea1dfaf5348331a0e0fbc5e8a3786e44c53f7 https://raw.githubusercontent.com/androidx/androidx/androidx-main/wear/wear_sdk/wear-sdk.jar
fetch_tool ecj.jar 05cc22a24e7982970f63a405fc6c820bc80b806f27f3c5a6236fc475f8f7152b https://repo.maven.apache.org/maven2/org/eclipse/jdt/ecj/3.40.0/ecj-3.40.0.jar
fetch_tool wff-validator.jar c454d89b284b2e4cc93bff9404f687b89044398a80cfdbf808f53ae8210a14b3 "$release/wff-validator.jar"
fetch_tool memory-footprint.jar d1850b63716e8ab98904aea2d40d7f7f326ce979999b9cd766fd5d7e133d462b "$release/memory-footprint.jar"
