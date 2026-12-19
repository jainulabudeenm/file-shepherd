#!/usr/bin/env bash
# Rebuild skills/drive-keeper.skill from skills/drive-keeper/.
# The folder is the source of truth. The .skill zip is the artifact npx installs.
# Run this after editing anything under skills/drive-keeper/.
set -euo pipefail

cd "$(dirname "$0")/.."

rm -f skills/drive-keeper.skill
cd skills
zip -qrD drive-keeper.skill drive-keeper -x '.*' -x '*/.*' -x '*__pycache__*'

echo "packed skills/drive-keeper.skill"
unzip -Z1 drive-keeper.skill | sed 's/^/  /'
