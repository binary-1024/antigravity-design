#!/usr/bin/env bash
# Sync committed HEAD snapshots of all domain plugins (`plugins/agy-project-pilot`
# and `plugins/agy-agent-guard`) into `~/.gemini/config/plugins/` (Antigravity ONLY).
#
# Design guarantees:
# 1. Strictly writes to `~/.gemini/config/plugins/` — NEVER touches `~/.agents/skills/`,
#    `~/.claude`, `~/.cursor`, or `~/.codex` (portable `skills/` are for external opt-in only).
# 2. Extracts from `git archive HEAD` so uncommitted draft edits never pollute global sessions.
# 3. Uses per-plugin atomic staging directory swaps so Antigravity never reads half-written bundles.

set -euo pipefail

PLUGIN_NAMES=("agy-project-pilot" "agy-agent-guard")
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GLOBAL_PLUGINS_ROOT="${HOME}/.gemini/config/plugins"

cd "${REPO_ROOT}"

if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
  echo "[sync-global] Skip: repository has no commits yet." >&2
  exit 0
fi

mkdir -p "${GLOBAL_PLUGINS_ROOT}"

GIT_REF="$(git describe --tags --always 2>/dev/null || git rev-parse --short HEAD)"
COMMIT_SHA="$(git rev-parse --short HEAD)"
SYNC_TIME="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"

STAGING_DIRS=()
LOCK_DIR="${GLOBAL_PLUGINS_ROOT}/.agy-sync.lock"
LOCK_ACQUIRED=0
cleanup() {
  for sdir in "${STAGING_DIRS[@]:-}"; do
    [[ -n "${sdir}" ]] && rm -rf "${sdir}"
  done
  if [[ "${LOCK_ACQUIRED}" == "1" ]]; then
    rmdir "${LOCK_DIR}" 2>/dev/null || true
  fi
}
trap cleanup EXIT

for _attempt in {1..30}; do
  if mkdir "${LOCK_DIR}" 2>/dev/null; then
    LOCK_ACQUIRED=1
    break
  fi
  sleep 0.1
done
if [[ "${LOCK_ACQUIRED}" != "1" ]]; then
  echo "[sync-global] Error: timed out acquiring ${LOCK_DIR}." >&2
  exit 1
fi

for PLUGIN_DIR_NAME in "${PLUGIN_NAMES[@]}"; do
  PLUGIN_REL_PATH="plugins/${PLUGIN_DIR_NAME}"
  if ! git cat-file -e "HEAD:${PLUGIN_REL_PATH}/plugin.json" 2>/dev/null; then
    echo "[sync-global] Error: ${PLUGIN_REL_PATH}/plugin.json not found in HEAD." >&2
    exit 1
  fi

  DEST_DIR="${GLOBAL_PLUGINS_ROOT}/${PLUGIN_DIR_NAME}"
  STAGE_DIR="${GLOBAL_PLUGINS_ROOT}/.${PLUGIN_DIR_NAME}.staging.$$"
  OLD_DIR="${GLOBAL_PLUGINS_ROOT}/.${PLUGIN_DIR_NAME}.old.$$"
  STAGING_DIRS+=("${STAGE_DIR}" "${OLD_DIR}")

  rm -rf "${STAGE_DIR}" "${OLD_DIR}"
  mkdir -p "${STAGE_DIR}"

  git archive HEAD "${PLUGIN_REL_PATH}" | tar -x -C "${STAGE_DIR}" --strip-components=2
  chmod +x "${STAGE_DIR}"/skills/*/scripts/*.py 2>/dev/null || true

  VERSION_STR="$(python3 - "${STAGE_DIR}/plugin.json" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as fh:
    print(json.load(fh)["version"])
PY
)"

  if [[ -f "${STAGE_DIR}/README.md" ]]; then
    printf "\n<!-- synced-from-git: version=%s ref=%s commit=%s synced_at=%s -->\n" \
      "${VERSION_STR}" "${GIT_REF}" "${COMMIT_SHA}" "${SYNC_TIME}" >> "${STAGE_DIR}/README.md"
  fi

  if [[ -e "${DEST_DIR}" || -L "${DEST_DIR}" ]]; then
    mv "${DEST_DIR}" "${OLD_DIR}"
  fi
  mv "${STAGE_DIR}" "${DEST_DIR}"
  rm -rf "${OLD_DIR}"

  echo "[${PLUGIN_DIR_NAME}] Synced v${VERSION_STR} (${GIT_REF}, commit ${COMMIT_SHA}) -> ${DEST_DIR}"
done
