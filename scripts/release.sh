#!/usr/bin/env bash
# Bump version across all domain plugins, rebuild portable `skills/*`, verify all
# static/dogfood/parity gates, commit atomically, create annotated Git tag `vX.Y.Z`,
# and sync both Antigravity plugins to `~/.gemini/config/plugins/`.
#
# Usage:
#   ./scripts/release.sh 0.6.0 "双插件领域拆分、新增代码质量评估技能并支持跨 Agent 便携导出"
#   ./scripts/release.sh v0.6.0 "重大架构升级"

set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <version> [release_message]" >&2
  echo "Example: $0 0.6.0 \"双插件拆分与新增代码评估技能\"" >&2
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

if git rev-parse --verify "refs/tags/${TAG_NAME}" >/dev/null 2>&1; then
  echo "[release] Error: Git tag '${TAG_NAME}' already exists." >&2
  exit 1
fi

if [[ ! -f "${REPO_ROOT}/CHANGELOG.md" ]] || ! grep -Eq "^## \[v?${CLEAN_VER//./\\.}\]" "${REPO_ROOT}/CHANGELOG.md"; then
  echo "[release] Error: CHANGELOG.md is missing section '## [${CLEAN_VER}]'. Add release notes before tagging." >&2
  exit 1
fi

PREV_VER="$(tr -d '[:space:]' < "${REPO_ROOT}/VERSION" 2>/dev/null || echo "")"
RELEASE_COMMITTED=0

set_all_versions() {
  local target_ver="$1"
  printf "%s\n" "${target_ver}" > "${REPO_ROOT}/VERSION"
  python3 - "${REPO_ROOT}/plugins" "${target_ver}" <<'PY'
import json
import sys
from pathlib import Path

plugins_root = Path(sys.argv[1])
ver = sys.argv[2]
for manifest_path in sorted(plugins_root.glob("*/plugin.json")):
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["version"] = ver
    manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
}

restore_version_on_fail() {
  if [[ -n "${PREV_VER}" ]]; then
    git reset -q 2>/dev/null || true
    set_all_versions "${PREV_VER}"
    python3 "${REPO_ROOT}/scripts/build-portable-skills.py" >/dev/null 2>&1 || true
  fi
}

trap 'if [[ "${RELEASE_COMMITTED}" == "0" ]]; then restore_version_on_fail; fi' EXIT

# 1. Update VERSION and all plugins/*/plugin.json manifests
set_all_versions "${CLEAN_VER}"

# 2. Rebuild top-level portable `skills/` distribution from `plugins/`
echo "[release] Rebuilding portable Agent Skills distribution (skills/)..."
python3 "${REPO_ROOT}/scripts/build-portable-skills.py"

# 3. Mandatory pre-release verification gate (static rules, parity, helper scripts, self-dogfooding, and cross-repo regression)
echo "[release] Running pre-release verification suite (evals/test_plugin_and_scripts.py)..."
if ! python3 "${REPO_ROOT}/evals/test_plugin_and_scripts.py"; then
  echo "[release] ABORTED: Pre-release verification failed. Restoring VERSION=${PREV_VER}." >&2
  exit 1
fi

CROSS_ARGS=()
if [[ "${AGY_SKIP_TELEMETRY_PROBE:-0}" == "1" ]]; then
  CROSS_ARGS+=("--skip-telemetry")
fi
echo "[release] Running multi-dimension cross-repo regression suite (evals/cross_repo_regression.py)..."
if ! python3 "${REPO_ROOT}/evals/cross_repo_regression.py" "${CROSS_ARGS[@]+"${CROSS_ARGS[@]}"}"; then
  echo "[release] ABORTED: Cross-repo multi-dimension regression failed. Restoring VERSION=${PREV_VER}." >&2
  exit 1
fi

# 4. Stage all repository changes (respecting .gitignore) so docs/evals/skills/scripts never drift outside the tag
git add -A
echo "[release] Staged entries for ${TAG_NAME}:"
git status --short

AGY_SKIP_HOOK_SYNC=1 git commit -m "chore(release): ${TAG_NAME} - ${SUMMARY}"
RELEASE_COMMITTED=1

# 5. Create annotated tag
git tag -a "${TAG_NAME}" -m "${TAG_NAME}: ${SUMMARY}"

# 6. Sync tagged snapshots to ~/.gemini/config/plugins/{agy-project-pilot,agy-agent-guard}
"${REPO_ROOT}/scripts/sync-global.sh"

echo "[release] Released ${TAG_NAME} and updated global Antigravity plugins."
