#!/usr/bin/env bash
# Rebuild skills/file-shepherd.skill from skills/file-shepherd/.
# The folder is the source of truth, and npx installs the folder. The .skill zip is for upload to claude.ai.
# Run this after editing anything under skills/file-shepherd/.
set -euo pipefail

cd "$(dirname "$0")/.."

rm -f skills/file-shepherd.skill
cd skills
zip -qrD file-shepherd.skill file-shepherd -x '.*' -x '*/.*' -x '*__pycache__*'

echo "packed skills/file-shepherd.skill"
unzip -Z1 file-shepherd.skill | sed 's/^/  /'
