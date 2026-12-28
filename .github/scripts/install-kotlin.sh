#!/usr/bin/env bash
set -euo pipefail
umask 077

# JetBrains/kotlin v2.2.21 release asset digest, checked against the official
# GitHub release metadata. Do not execute any downloaded bootstrap script.
readonly url='https://github.com/JetBrains/kotlin/releases/download/v2.2.21/kotlin-compiler-2.2.21.zip'
readonly sha='a623871f1cd9c938946948b70ef9170879f0758043885bbd30c32f024e511714'
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
install_dir="$(mktemp -d -- "${RUNNER_TEMP:?CI runner temp required}/kotlin-2.2.21.XXXXXXXX")"
archive="$install_dir/compiler.zip"
complete=0
trap 'if (( ! complete )); then rm -rf -- "$install_dir"; fi' EXIT
if [[ -n "${KOTLIN_COMPILER_ZIP:-}" ]]; then
  cp -- "$KOTLIN_COMPILER_ZIP" "$archive"
else
  curl -q --fail --silent --show-error --location --globoff --proto '=https' --proto-redir '=https' \
    --retry 3 --max-time 180 --output "$archive" -- "$url"
fi
python3 "$script_dir/verify-ci-inputs.py" sha256 "$sha" "$archive"
unzip -q "$archive" -d "$install_dir"
rm -- "$archive"
"$install_dir/kotlinc/bin/kotlin" -version
printf '%s\n' "$install_dir/kotlinc/bin" >> "${GITHUB_PATH:?GitHub PATH file required}"
complete=1
