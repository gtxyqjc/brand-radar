#!/usr/bin/env bash
set -euo pipefail
pending=$(python3 scripts/translate.py --pending)
if [ "$pending" = 0 ]; then
  echo 'No untranslated English titles.'
  exit 0
fi
translation_dir=$(mktemp -d)
trap 'rm -rf "$translation_dir"' EXIT
curl --fail --location --proto '=https' --max-time 90 --max-filesize 150000000   https://argos-net.com/v1/translate-en_zh-1_9.argosmodel -o "$translation_dir/model.argosmodel"
python3 -m pip install --disable-pip-version-check --only-binary=:all: ctranslate2==4.6.0 sentencepiece==0.2.0
python3 scripts/translate.py --model "$translation_dir/model.argosmodel"
