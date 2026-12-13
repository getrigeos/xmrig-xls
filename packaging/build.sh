#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Thin wrapper around the XMRig build. Run in a fresh source tree per target.
set -euo pipefail
src="$(cd "$(dirname "$0")/.." && pwd)"
platform=${1:-}
out="$src/build/xls/$platform"
mkdir -p "$out"
export SOURCE_DATE_EPOCH=1797120000
options=(-DCMAKE_BUILD_TYPE=Release -DWITH_OPENCL=OFF -DWITH_CUDA=OFF)
binary=xmrig-xls
grep -q 'kDefaultDonateLevel = 1;' "$src/src/donate.h"
grep -q 'kMinimumDonateLevel = 1;' "$src/src/donate.h"
case "$platform" in
    linux-static|linux|jammy|noble|resolute)
        # Upstream builds use libuv, hwloc and OpenSSL from scripts/build_deps.sh.
        # Keep all of its configure flags. Check each archive before extraction.
        if [[ "$platform" = linux-static ]]; then
            options+=(-DBUILD_STATIC=ON)
        fi
        if [[ -z "${XMRIG_DEPS:-}" ]]; then
            export XMRIG_DEPS="$src/scripts/deps"
            export XMRIG_SHA256="$src/packaging/dependencies.sha256"
            export XMRIG_WGET="$(command -v wget)"
            (cd "$src/scripts"; PATH="$src/packaging/checks:$PATH" ./build_deps.sh)
        fi
        ;;
    windows-gcc-x64|macos-arm64|macos-x64)
        upstream=17c82cb8c06074497f371ec2045364783f2053ba
        deps_repo=${XMRIG_DEPS_REPO:-"$src/build/xmrig-deps"}
        if [[ ! -d "$deps_repo" ]];then
            git clone https://github.com/xmrig/xmrig-deps.git "$deps_repo"
            git -C "$deps_repo" checkout --detach "$upstream"
        fi
        test "$(git -C "$deps_repo" rev-parse HEAD)" = "$upstream"
        git -C "$deps_repo" diff --exit-code HEAD -- gcc/x64 macos
        if [[ "$platform" = windows-gcc-x64 ]];then
            XMRIG_DEPS="$(cygpath -m "$deps_repo/gcc/x64")"
            options+=(-G "MinGW Makefiles")
            binary=xmrig-xls.exe
        else
            arch=${platform#macos-}
            XMRIG_DEPS="$deps_repo/macos/$arch"
            if [[ "$arch" = x64 ]]; then arch=x86_64;fi
            options+=(-DCMAKE_OSX_ARCHITECTURES="$arch" -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0)
        fi
        ;;
    *) echo "usage: $0 linux-static|linux|jammy|noble|resolute|windows-gcc-x64|macos-arm64|macos-x64" >&2; exit 2;;
esac
for lib in uv hwloc ssl crypto;do test -s "$XMRIG_DEPS/lib/lib$lib.a";done
cmake -S "$src" -B "$out" -DXMRIG_DEPS="$XMRIG_DEPS" "${options[@]}"
cmake --build "$out" --parallel "${JOBS:-4}"
case "$platform" in
    windows-gcc-x64) strip "$out/$binary" ;;
    macos-*) codesign -s - --force "$out/$binary"; codesign --verify --strict "$out/$binary" ;;
    linux-static)
        if readelf -l "$out/$binary" | grep -q INTERP || readelf -d "$out/$binary" | grep -q NEEDED;then
            echo 'Static binary has a runtime dependency' >&2; exit 1
        fi
        ;;
esac
printf '%s\n' "$out/$binary"
