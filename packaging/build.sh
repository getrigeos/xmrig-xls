#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Build a public Linux target or cross-compile a driver-free Win64 target.
set -euo pipefail
case "${1:-}" in
  linux|windows) platform=$1 ;;
  *) echo 'usage: packaging/build.sh linux|windows' >&2; exit 2 ;;
esac
src="$(cd "$(dirname "$0")/.." && pwd)"
r="$src/build/xls"
d="$r/$platform"
dep="$d/deps"
export SOURCE_DATE_EPOCH=1797120000
mkdir -p "$r/deps" "$dep/include" "$dep/lib"
(
 cd "$r/deps"
 for url in \
   https://dist.libuv.org/dist/v1.53.0/libuv-v1.53.0.tar.gz \
   https://download.open-mpi.org/release/hwloc/v2.15/hwloc-2.15.0.tar.gz \
   https://github.com/openssl/openssl/releases/download/openssl-3.5.9/openssl-3.5.9.tar.gz
 do
   file="${url##*/}"
   if [[ ! -s "$file" ]];then
     curl --fail --silent --show-error --location --retry 2 --proto '=https' "$url" -o "$file.part"
     mv "$file.part" "$file"
   fi
 done
 sha256sum -c "$src/packaging/dependencies.sha256"
)
cd "$d"
if [[ "$platform" = linux ]]; then
 export CC="${CC:-gcc}" CXX="${CXX:-g++}"
 opt=(); hwopt=(); ossl=(linux-x86_64)
 opts=(-DCMAKE_ASM_COMPILER="$CC" -DWITH_MSR=ON)
 if [[ -n "${XLS_SYSROOT:-}" ]]; then opts+=(-DCMAKE_SYSROOT="$XLS_SYSROOT"); fi
else
 export CC=x86_64-w64-mingw32-gcc CXX=x86_64-w64-mingw32-g++
 opt=(-DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_PROCESSOR=x86_64 -DCMAKE_RC_COMPILER=x86_64-w64-mingw32-windres)
 hwopt=(--host=x86_64-w64-mingw32); ossl=(mingw64 --cross-compile-prefix=x86_64-w64-mingw32-)
 opts=("${opt[@]}" -DCMAKE_ASM_COMPILER="$CC" -DCMAKE_EXE_LINKER_FLAGS=-Wl,--no-insert-timestamp)
fi
function extract(){
 if [[ ! -d "$1" ]];then tar xzf "$r/deps/$1.tar.gz";fi
}
function sslbuild(){
 extract openssl-3.5.9
 cd openssl-3.5.9
 if [[ "$platform" == windows ]];then unset CC CXX;fi
 ./Configure "${ossl[@]}" no-shared no-module no-dso no-pinshared no-apps no-tests no-docs no-makedepend \
  no-legacy no-engine no-autoload-config no-ssl3 no-dtls no-srp no-comp no-quic \
  no-aria no-bf no-blake2 no-camellia no-cast no-des no-idea no-md4 no-mdc2 no-ocb no-rc2 no-rc4 \
  no-rmd160 no-seed no-siv no-sm2 no-sm3 no-sm4 no-whirlpool no-argon2 no-scrypt no-ec2m no-dsa \
  no-gost no-ml-dsa no-slh-dsa no-cms no-ts no-ct no-cmp no-srtp no-rfc3779 no-http no-ui-console \
  no-integrity-only-ciphers no-tls-deprecated-ec no-multiblock \
  -ffunction-sections -fdata-sections -O2
 make -j 6 build_libs
 cp -r include/openssl "$d/deps/include/"
 cp libcrypto.a libssl.a "$d/deps/lib/"
}
function uvbuild(){
 extract libuv-v1.53.0
 cmake -S libuv-v1.53.0 -B libuv-build -DCMAKE_BUILD_TYPE=Release -DLIBUV_BUILD_TESTS=OFF -DLIBUV_BUILD_BENCH=OFF -DLIBUV_BUILD_SHARED=OFF "${opt[@]}"
 cmake --build libuv-build --target uv_a -j 4
 cp -r libuv-v1.53.0/include/. deps/include/
 cp "$(find libuv-build -name 'libuv*.a' |head -1)" deps/lib/libuv.a
}
function hwbuild(){
 extract hwloc-2.15.0
 cd hwloc-2.15.0
 ./configure "${hwopt[@]}" --disable-shared --enable-static --disable-io --disable-libudev --disable-libxml2 --disable-cairo --disable-plugins --disable-libnuma --disable-dependency-tracking
 make -C hwloc -j 4
 cp -r include/hwloc include/hwloc.h "$d/deps/include/"
 cp hwloc/.libs/libhwloc.a "$d/deps/lib/"
}
procs=()
for p in ssl uv hw;do
 case "$p" in ssl)test -f deps/lib/libssl.a && continue;;uv)test -f deps/lib/libuv.a && continue;;hw)test -f deps/lib/libhwloc.a && continue;;esac
 ("$p"build) >"$p.log" 2>&1 & procs+=($!)
done
status=0
for x in "${procs[@]}";do wait "$x" || status=1;done
ls -lh deps/lib/ |awk '{print $5,$NF}'
for p in ssl uv hw;do grep -m3 -Ei 'fatal error|error:|^CMake Error|no rule' "$p.log"|cut -c1-155||true;done
if [[ "$status" != 0 ]];then exit "$status";fi
test -f "$dep"/lib/libcrypto.a
test -f "$dep"/lib/libhwloc.a
test -f "$dep"/lib/libuv.a
grep -q 'kDefaultDonateLevel = 1;' "$src/src/donate.h"
grep -q 'kMinimumDonateLevel = 1;' "$src/src/donate.h"
cmake -S "$src" -B "$d/client" -DCMAKE_BUILD_TYPE=Release -DXMRIG_DEPS="$dep" \
 -DOPENSSL_ROOT_DIR="$dep" -DOPENSSL_INCLUDE_DIR="$dep/include" -DOPENSSL_CRYPTO_LIBRARY="$dep/lib/libcrypto.a" -DOPENSSL_SSL_LIBRARY="$dep/lib/libssl.a" \
 -DUV_LIBRARY="$dep/lib/libuv.a" -DHWLOC_LIBRARY="$dep/lib/libhwloc.a" -DUV_INCLUDE_DIR="$dep/include" -DHWLOC_INCLUDE_DIR="$dep/include" \
 -DWITH_HWLOC=ON -DWITH_OPENCL=OFF -DWITH_CUDA=OFF -DWITH_TLS=ON -DWITH_HTTP=ON -DWITH_KAWPOW=OFF -DWITH_GHOSTRIDER=OFF -DWITH_EMBEDDED_CONFIG=OFF \
 "${opts[@]}" > "$d/configure.log" 2>&1 || { tail -12 "$d/configure.log";exit 1; }
cmake --build "$d/client" -j8 > "$d/build.log" 2>&1 || { grep -m8 -Ei 'error:|undefined reference|No rule|not found|cannot find' "$d/build.log"|cut -c1-210;tail -4 "$d/build.log";exit 1; }
cd "$d/client"
if [[ "$platform" == linux ]];then
 strip xmrig-xls
 readelf --version-info xmrig-xls|grep -oE 'GLIBC_[0-9.]+'|sort -Vu|tail -3
 readelf -d xmrig-xls |grep NEEDED|cut -c1-98
 ./xmrig-xls --version|head -6
else
 x86_64-w64-mingw32-strip xmrig-xls.exe
 x86_64-w64-mingw32-objdump -p xmrig-xls.exe|grep 'DLL Name'
fi
sha256sum xmrig-xls*
