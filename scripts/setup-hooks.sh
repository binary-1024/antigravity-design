#!/usr/bin/env bash
# Enable versioned Git hooks (`.githooks/`) and run an immediate sync to global.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

chmod +x "${REPO_ROOT}/scripts/"*.sh "${REPO_ROOT}/.githooks/"*
git config core.hooksPath .githooks
echo "[setup-hooks] Configured git core.hooksPath -> .githooks"

"${REPO_ROOT}/scripts/sync-global.sh"
