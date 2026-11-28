#!/usr/bin/env bash
# Bump version, commit, create annotated Git tag `vX.Y.Z`, and sync global plugin.
#
# Usage:
#   ./scripts/release.sh 0.0.2 "新增某某工作流规范"
#   ./scripts/release.sh v0.1.0 "重大升级"

set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <version> [release_message]" >&2
  echo "Example: $0 0.0.2 \"优化 Swarm verifier 规则\"" >&2
  exit 1
fi

RAW_VER="$1"
CLEAN_VER="${RAW_VER#v}"
TAG_NAME="v${CLEAN_VER}"
SUMMARY="${2:-Release ${TAG_NAME}}"

if ! [[ "${CLEAN_VER}" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]]; then
  echo "[release] Invalid semantic version: '${RAW_VER}' (expected X.Y.Z or vX.Y.Z)" >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

if git rev-parse "${TAG_NAME}" >/dev/null 2>&1; then
  echo "[release] Error: Git tag '${TAG_NAME}' already exists." >&2
  exit 1
fi

# 1. Update VERSION file
printf "%s\n" "${CLEAN_VER}" > "${REPO_ROOT}/VERSION"

# 2. Update version field inside plugins/agy-project-pilot/plugin.json
python3 - "${REPO_ROOT}/plugins/agy-project-pilot/plugin.json" "${CLEAN_VER}" <<'PY'
import json
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1])
new_ver = sys.argv[2]
data = json.loads(manifest_path.read_text(encoding="utf-8"))
data["version"] = new_ver
manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY

# 3. Stage plugin changes + VERSION, commit (skip post-commit sync once since we re-sync right after tagging)
git add VERSION plugins/agy-project-pilot
AGY_SKIP_HOOK_SYNC=1 git commit -m "chore(release): ${TAG_NAME} - ${SUMMARY}"

# 4. Create annotated tag
git tag -a "${TAG_NAME}" -m "${TAG_NAME}: ${SUMMARY}"

# 5. Sync tagged snapshot to ~/.gemini/config/plugins/agy-project-pilot
"${REPO_ROOT}/scripts/sync-global.sh"

echo "[release] Released ${TAG_NAME} and updated global Gemini/Antigravity plugin."
