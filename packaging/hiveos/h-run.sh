#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname "$0")"
config="${CUSTOM_CONFIG_FILENAME:-$PWD/config.json}"
if [[ ! -s $config ]]; then
    echo "XMRig-XLS requires a valid flight sheet and payout wallet" >&2
    exit 1
fi
args=(-c "$config")
if [[ -n "${CUSTOM_LOG_BASENAME:-}" ]]; then
    mkdir -p "$(dirname "$CUSTOM_LOG_BASENAME")"
    args+=(--log-file="$CUSTOM_LOG_BASENAME.log")
fi
exec ./xmrig-xls "${args[@]}"
