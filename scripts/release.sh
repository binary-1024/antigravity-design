#!/usr/bin/env bash
# Bump version, verify all static/dogfood gates, commit atomically, create annotated
# Git tag `vX.Y.Z`, and sync global plugin snapshot to ~/.gemini/config/plugins/.
#
# Usage:
#   ./scripts/release.sh 0.5.0 "新增面向 Agent 的数据契约与盲测护栏技能及评测体系"
#   ./scripts/release.sh v0.5.0 "重大升级"

set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <version> [release_message]" >&2
  echo "Example: $0 0.5.0 \"新增数据契约与盲测护栏技能\"" >&2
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

PREV_VER="$(tr -d '[:space:]' < "${REPO_ROOT}/VERSION" 2>/dev/null || echo "")"

restore_version_on_fail() {
  if [[ -n "${PREV_VER}" ]]; then
    printf "%s\n" "${PREV_VER}" > "${REPO_ROOT}/VERSION"
    python3 - "${REPO_ROOT}/plugins/agy-project-pilot/plugin.json" "${PREV_VER}" <<'PY'
import json
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1])
old_ver = sys.argv[2]
data = json.loads(manifest_path.read_text(encoding="utf-8"))
data["version"] = old_ver
manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
  fi
}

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

# 3. Mandatory pre-release verification gate (static rules, helper scripts, and self-dogfooding)
echo "[release] Running pre-release verification suite (evals/test_plugin_and_scripts.py)..."
if ! python3 "${REPO_ROOT}/evals/test_plugin_and_scripts.py"; then
  echo "[release] ABORTED: Pre-release verification failed. Restoring VERSION=${PREV_VER}." >&2
  restore_version_on_fail
  exit 1
fi

# 4. Stage all repository changes (respecting .gitignore) so docs/evals/scripts never drift outside the tag
git add -A
echo "[release] Staged entries for ${TAG_NAME}:"
git status --short

AGY_SKIP_HOOK_SYNC=1 git commit -m "chore(release): ${TAG_NAME} - ${SUMMARY}"

# 5. Create annotated tag
git tag -a "${TAG_NAME}" -m "${TAG_NAME}: ${SUMMARY}"

# 6. Sync tagged snapshot to ~/.gemini/config/plugins/agy-project-pilot
"${REPO_ROOT}/scripts/sync-global.sh"

echo "[release] Released ${TAG_NAME} and updated global Gemini/Antigravity plugin."
