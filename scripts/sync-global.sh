#!/usr/bin/env bash
# Sync the committed HEAD snapshot of `plugins/agy-project-pilot` into
# `~/.gemini/config/plugins/agy-project-pilot` (Gemini / Antigravity ONLY).
#
# Design guarantees:
# 1. Strictly writes to `~/.gemini/config/plugins/` (never touches ~/.claude, ~/.cursor, ~/.codex).
# 2. Extracts from `git archive HEAD` so uncommitted draft edits never pollute global sessions.
# 3. Uses an atomic staging directory swap so Antigravity never reads a half-written bundle.

set -euo pipefail

PLUGIN_DIR_NAME="agy-project-pilot"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLUGIN_REL_PATH="plugins/${PLUGIN_DIR_NAME}"

GLOBAL_PLUGINS_ROOT="${HOME}/.gemini/config/plugins"
DEST_DIR="${GLOBAL_PLUGINS_ROOT}/${PLUGIN_DIR_NAME}"
STAGE_DIR="${GLOBAL_PLUGINS_ROOT}/.${PLUGIN_DIR_NAME}.staging.$$"

cd "${REPO_ROOT}"

if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
  echo "[sync-global] Skip: repository has no commits yet." >&2
  exit 0
fi

if ! git cat-file -e "HEAD:${PLUGIN_REL_PATH}/plugin.json" 2>/dev/null; then
  echo "[sync-global] Error: ${PLUGIN_REL_PATH}/plugin.json not found in HEAD." >&2
  exit 1
fi

mkdir -p "${GLOBAL_PLUGINS_ROOT}"
rm -rf "${STAGE_DIR}"
mkdir -p "${STAGE_DIR}"

cleanup() {
  rm -rf "${STAGE_DIR}"
}
trap cleanup EXIT

# Extract clean committed snapshot from HEAD (strip `plugins/agy-project-pilot/` prefix)
git archive HEAD "${PLUGIN_REL_PATH}" | tar -x -C "${STAGE_DIR}" --strip-components=2

# Ensure helper scripts across all plugin skills remain executable
chmod +x "${STAGE_DIR}"/skills/*/scripts/*.py 2>/dev/null || true

VERSION_STR="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "${STAGE_DIR}/plugin.json")"
GIT_REF="$(git describe --tags --always 2>/dev/null || git rev-parse --short HEAD)"
COMMIT_SHA="$(git rev-parse --short HEAD)"
SYNC_TIME="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"

if [[ -f "${STAGE_DIR}/README.md" ]]; then
  printf "\n<!-- synced-from-git: version=%s ref=%s commit=%s synced_at=%s -->\n" \
    "${VERSION_STR}" "${GIT_REF}" "${COMMIT_SHA}" "${SYNC_TIME}" >> "${STAGE_DIR}/README.md"
fi

# Atomic swap into ~/.gemini/config/plugins/agy-project-pilot
rm -rf "${DEST_DIR}"
mv "${STAGE_DIR}" "${DEST_DIR}"

echo "[agy-project-pilot] Synced v${VERSION_STR} (${GIT_REF}, commit ${COMMIT_SHA}) -> ${DEST_DIR}"
