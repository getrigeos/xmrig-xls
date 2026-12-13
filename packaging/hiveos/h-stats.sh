#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Sourced by the HiveOS agent. Clear the last sample on failure.
khs=0
stats=
_xls_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if _xls_sample=$(python3 -IB "$_xls_dir/hive.py" stats 2>/dev/null) && [[ $_xls_sample == *' {'* ]]; then
    khs="${_xls_sample%% *}"
    stats="${_xls_sample#* }"
fi
unset _xls_sample _xls_dir
