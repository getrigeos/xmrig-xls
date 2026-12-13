#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# HiveOS sources this file from its custom miner_config_gen function.
_xmrig_xls_config() {
    local home_dir
    home_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || return 1
    CUSTOM_TEMPLATE="${CUSTOM_TEMPLATE:-}" CUSTOM_URL="${CUSTOM_URL:-}" \
    CUSTOM_PASS="${CUSTOM_PASS:-x}" CUSTOM_USER_CONFIG="${CUSTOM_USER_CONFIG:-}" \
    CUSTOM_CONFIG_FILENAME="${CUSTOM_CONFIG_FILENAME:-$home_dir/config.json}" \
    WAL="${WAL:-}" WORKER_NAME="${WORKER_NAME:-}" RIG_NAME="${RIG_NAME:-}" \
    python3 -IB "$home_dir/hive.py" configure
}
_xmrig_xls_config || { return 1 2>/dev/null || exit 1; }
unset -f _xmrig_xls_config
