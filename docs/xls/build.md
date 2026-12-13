# Building XMRig-XLS

[HiveOS 安装教程、命名规则和发布检查](hiveos.zh-CN.md) · [Tagged miner source](https://github.com/getrigeos/xmrig-xls/tree/v6.27.0-xls.3)

The reference is [XMRig v6.27.0](https://github.com/xmrig/xmrig/tree/be97bc8f864fdd94b1c336c8ee62136578f0b080). This project maintains the XLS protocol in the public [getrigeos/xmrig-xls](https://github.com/getrigeos/xmrig-xls) fork. The reference CPU profile selection, cache detection, RandomX kernel, MSR implementation, compiler flags, dependency scripts and developer donation are unchanged. The CPU worker checks XLS results against the 256-bit Scruple target. GPU backends are disabled because XLS work validation is implemented for CPU workers. The Windows package omits MSR support and kernel drivers.

Use a clean checkout for each target. The packaging wrapper delegates to the original CMake project, takes the version from the repo and never uses `-march=native`. Dependencies are libuv 1.53.0, hwloc 2.15.0 and OpenSSL 3.5.9.

| Release target | Build environment | Runtime checks |
| --- | --- | --- |
| `linux-static-x64` | Alpine 3.23, GCC 15.2.0, musl, `BUILD_STATIC=ON` | No dynamic loader or `NEEDED` libraries. Also used by HiveOS. |
| `jammy-x64` | Ubuntu 22.04, GCC 11.4.0 | Native Linux |
| `noble-x64` | Ubuntu 24.04, GCC 13.3.0 | Native Linux |
| `resolute-x64` | Ubuntu 26.04, GCC 15.2.0 | Native Linux |
| `windows-gcc-x64` | MSYS2 UCRT64 GCC 16.2.0 Rev6, MinGW Makefiles | Wine x64. No native Windows run. |
| `macos-arm64` | Apple Clang 16, macOS SDK 15.2, deployment target 11 | Apple silicon |
| `macos-x64` | Apple Clang 16, macOS SDK 15.2, deployment target 11 | Cross-compiled. Architecture, linked libraries and ad-hoc signature checked. |

This release does not include MSVC, Windows ARM64 or FreeBSD binaries. The [upstream downloads](https://xmrig.com/download) are reference builds for these comparisons. Only XMRig-XLS understands the InnovPool XLS job format.

## Linux

Install Bash, Git, CMake, GCC, G++, make, binutils, Perl, Python 3, GNU wget, coreutils, autotools and Linux development headers. Follow the [upstream Linux instructions](https://xmrig.com/docs/miner/build/ubuntu). Run the following in the matching Linux distribution.

```sh
git clone --branch v6.27.0-xls.3 https://github.com/getrigeos/xmrig-xls.git
cd xmrig-xls
bash packaging/build.sh linux-static
```

Use `jammy`, `noble` or `resolute` instead of `linux-static` for native Ubuntu builds. The wrapper runs the original `scripts/build_deps.sh` with a download helper that verifies each archive against `packaging/dependencies.sha256`. For offline builds, set `XMRIG_DEPS` to the absolute path to the resulting `scripts/deps`. The release was built from verified archives cached in isolated build environments.

## Windows and macOS

Use [XMRig's Windows build instructions](https://xmrig.com/docs/miner/build/windows) with UCRT64 GCC, mingw32-make and CMake. The release used the Windows compiler and CMake under Wine. On macOS, use the Xcode command line tools, Git, Bash and CMake. Both platforms use [xmrig-deps](https://github.com/xmrig/xmrig-deps/tree/17c82cb8c06074497f371ec2045364783f2053ba), pinned to the release-era commit. Set `XMRIG_DEPS_REPO` to an existing clean checkout of that revision to skip the download.

```sh
# Windows, in an MSYS2 UCRT64 shell
bash packaging/build.sh windows-gcc-x64
# macOS
bash packaging/build.sh macos-arm64
bash packaging/build.sh macos-x64
```

## Test

```sh
export XMRIG_XLS="$PWD/build/xls/linux-static/xmrig-xls"
python3 -B tests/xls/test_xls.py -v
python3 -B tests/xls/compare_profiles.py /path/to/reference/xmrig "$XMRIG_XLS"
```

The loopback tests require Python 3 with SSL, a C++ compiler and the OpenSSL command line. They exercise certificate identity, SNI, target arithmetic, nonce ranges, HiveOS and a real CPU submission. Set `XMRIG_XLS` or the binary tests are skipped. The profile test compares the saved `rx` thread list with the matching official static or Ubuntu binary. It opens a loopback socket and never sends a real job. Ten synthetic hwloc layouts supplement the local host. Use hardware for benchmarking.

## Package

Copy each executable into a directory named for the release target in the table. Pass a dependency source directory with the unmodified license files from all three libraries.

```sh
python3 -B packaging/build-release.py --input dist --deps scripts/build --out release
(cd release && sha256sum -c SHA256SUMS)
python3 -B tests/xls/check_release.py release
```

The desktop packages include a versioned directory, `config.json`, executable, license files, README, examples and `SHA256SUMS`. The CPU and RandomX fields come from `src/config.json`. Only the pool entries are replaced. Check hashes before editing or starting the miner, which can save an automatic CPU profile. The [HiveOS Custom miner](https://github.com/minershive/hiveos-linux/blob/master/hive/miners/custom/README.md) archive has a fixed top-level directory `xmrig-xls` and a version without hyphens. HiveOS supplies its own configuration.

## HiveOS package naming and publication

The [HiveOS packaging guide](https://github.com/minershive/hiveos-linux/blob/master/hive/miners/custom/README.md#packaging) defines a versioned filename as `<miner>-<version>.tar.gz`. The [installer](https://github.com/minershive/hiveos-linux/blob/72cae73d1f2788b999df30773091cad72e068de7/hive/miners/custom/custom-get#L21-L26) splits the stem at the last hyphen. The [flight sheet handler](https://github.com/minershive/hiveos-linux/blob/72cae73d1f2788b999df30773091cad72e068de7/hive/miners/custom/h-config.sh) checks the detected miner name.

* Keep `xmrig-xls` in the flight sheet, the top-level directory and `CUSTOM_NAME`.
* Keep the Git tag `v6.27.0-xls.3` and runtime version `6.27.0-xls.3`. In the package version only, replace hyphens with underscores. Use `CUSTOM_VERSION=6.27.0_xls.3`.
* Publish [xmrig-xls-6.27.0_xls.3.tar.gz](https://github.com/getrigeos/xmrig-xls/releases/download/v6.27.0-xls.3/xmrig-xls-6.27.0_xls.3.tar.gz). Use this exact basename at the end of the installation URL. Keep `h-config.sh`, `h-run.sh`, `h-stats.sh` and `xmrig-xls` executable.
* Commit all source and packaging changes to the public fork. Build from that commit, tag it, and publish the archives together with `SHA256SUMS`. Check the downloaded assets and the source link before changing the pool guide and flight sheets.

The packaging script validates the manifest. The release check tests the parsed archive name, directory layout, mode bits, configuration path and executable hash against the static Linux build.

## Protocol

InnovPool sends `mining.notify` with nine fields. The miner validates the ID, full header, RandomX seed, network bits, first and last nonce, clean flag, integer share difficulty and 32-byte target. The header stores the 64-bit nonce at byte 77 in little-endian order. Each job spans one aligned 2³²-nonce interval. CPU threads vary the low word. Submitted shares keep the high word of the originating job even when a new template arrives. Accepted hashes are less than or equal to the effective target in big-endian order.

For the pool's current wire format see the [InnovPool XLS protocol](https://xls.innovpool.com/docs/xls-pool-api.md) or the [alternate domain](https://xls.innovlab.cc/docs/xls-pool-api.md). Use the [Scruple mainnet implementation](https://github.com/scruple-money/scruple/tree/cdfa09f4f15dd4a365e2fd7685f5e944498e1061) when checking consensus behavior.

## Reproduce the HiveOS executable

The HiveOS Custom package and the Linux static x86-64 archive contain the same executable. The published tag was independently rebuilt in Alpine 3.23.8 for x86-64 with musl and GCC 15.2.0. For a fresh container, install these prerequisites as the container administrator.

```sh
apk add --no-cache bash git wget coreutils build-base cmake autoconf automake libtool linux-headers openssl openssl-dev perl python3 ca-certificates
```

Use a regular build user with an empty, writable `/work`. Put the repository root directly there. The dependency scripts embed absolute hwloc header paths. A build in `/work/src` passed the tests but produced a different executable digest. For the v6.27.0-xls.3 comparison, use the commands below with Bash, network access to the upstream dependencies and no existing dependency tree.

```bash
set -euo pipefail
cd /work
git clone --branch v6.27.0-xls.3 --depth 1 https://github.com/getrigeos/xmrig-xls.git .
test "$(git rev-parse HEAD)" = 4a6eea94b8c17388f7dedc1b9b564aff84033cca
unset XMRIG_DEPS
JOBS=3 bash packaging/build.sh linux-static
export XMRIG_XLS="$PWD/build/xls/linux-static/xmrig-xls"
python3 -B tests/xls/test_xls.py -v
expected=2ac9856c85f635668bf7c6a7bad535be29549ace5982cbab45be809bdaafd920
printf '%s  %s\n' "$expected" "$XMRIG_XLS" | sha256sum -c -
```

The SHA-256 above is for the executable inside both packages. Use the [release checksums](https://github.com/getrigeos/xmrig-xls/releases/download/v6.27.0-xls.3/SHA256SUMS) to verify the archives themselves. This result applies to the stated toolchain and path. Other environments may produce different bytes.
