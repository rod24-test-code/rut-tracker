#!/usr/bin/env bash
set -euo pipefail

# Reviewed official release:
# https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1
# Published checksums:
# https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_checksums.txt
version="8.30.1"
archive="gitleaks_${version}_linux_x64.tar.gz"
expected="551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"

if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
  printf '%s\n' "STOP: This installer is pinned for Linux x86_64 only." >&2
  exit 1
fi

work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
base="https://github.com/gitleaks/gitleaks/releases/download/v${version}"

curl --fail --location --silent --show-error \
  "$base/gitleaks_${version}_checksums.txt" -o "$work/checksums.txt"
published="$(awk -v name="$archive" '$2 == name { print $1 }' "$work/checksums.txt")"
if [[ "$published" != "$expected" ]]; then
  printf '%s\n' "STOP: Published checksum differs from the reviewed pin." >&2
  exit 1
fi

curl --fail --location --silent --show-error \
  "$base/$archive" -o "$work/$archive"
printf '%s  %s\n' "$expected" "$work/$archive" | sha256sum --check --strict

# Extract and install only after checksum verification succeeds.
tar -xzf "$work/$archive" -C "$work" gitleaks
mkdir -p "$HOME/.local/bin"
install -m 0755 "$work/gitleaks" "$HOME/.local/bin/gitleaks"
"$HOME/.local/bin/gitleaks" version
