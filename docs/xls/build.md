# Building XMRig-XLS

The base is [XMRig v6.27.0](https://github.com/xmrig/xmrig/tree/be97bc8f864fdd94b1c336c8ee62136578f0b080). Use a Linux x86-64 build host with Git, GCC, G++, make, binutils, CMake 3.20+, Perl, Python 3, curl and standard GNU tools. The Windows target uses a MinGW-w64 x86-64 POSIX cross compiler, including windres.

## Build

```sh
git clone --branch v6.27.0-xls.2 https://github.com/getrigeos/xmrig-xls.git
cd xmrig-xls
bash packaging/build.sh linux
bash packaging/build.sh windows
```

The script checks the downloaded archives against `packaging/dependencies.sha256`. It builds libuv 1.53.0, hwloc 2.15.0 and OpenSSL 3.5.9 from source, then links their static libraries. CUDA, OpenCL, KawPow, GhostRider and the embedded default configuration are disabled. The public source keeps upstream's default and minimum 1% developer donation. Windows builds omit MSR driver support.

Linux release binaries were built with GCC 9.3 and an Ubuntu 20.04 sysroot. Use a compatible native toolchain or export `CC` and `CXX` pointing to compiler wrappers with the matching sysroot, then set `XLS_SYSROOT` for CMake. Building against a newer libc may increase the system requirement. The Windows release uses MinGW-w64 GCC 13 POSIX. Outputs are under `build/xls/linux/client` and `build/xls/windows/client`.

## Test

```sh
XMRIG_XLS="$PWD/build/xls/linux/client/xmrig-xls" python3 -B tests/xls/test_xls.py
```

Use a host with the OpenSSL command line and Python SSL support. The loopback TLS test verifies the requested server name and accepts a trusted local certificate. Both an untrusted issuer and a different hostname must fail before subscription.

The test suite compares the miner's target calculation to Python integers, checks interval boundaries and malformed jobs, validates both wallet types, and checks HiveOS payout modes, telemetry and backups. The loopback fixture uses a synthetic address, a local TCP socket and one CPU thread. It requires the Linux binary. Omitting `XMRIG_XLS` skips the loopback case.

## Package

```sh
python3 -B packaging/build-release.py \
  --linux build/xls/linux/client/xmrig-xls \
  --windows build/xls/windows/client/xmrig-xls.exe \
  --deps build/xls/linux --out build/xls/release
(cd build/xls/release && sha256sum -c SHA256SUMS.txt)
```

The HiveOS package uses `xmrig-xls-6.27.0_xls.2.tar.gz`. Its version segment has no hyphens because the HiveOS custom installer splits the archive name at the last hyphen. The extracted top-level directory and the Custom miner field are both `xmrig-xls`. See the [HiveOS custom miner interface](https://github.com/minershive/hiveos-linux/blob/master/hive/miners/custom/README.md).

## Protocol

InnovPool sends `mining.notify` with nine fields. The miner validates the ID, full header, RandomX seed, network bits, first and last nonce, clean flag, integer share difficulty and 32-byte target. The header stores the 64-bit nonce at byte 77 in little-endian order. Each job spans one aligned 2³²-nonce interval. CPU threads vary the low word. Submitted shares keep the high word of the originating job even when a new template arrives. Accepted hashes are less than or equal to the effective target in big-endian order.

For the pool's current wire format see the [InnovPool XLS protocol](https://xls.innovpool.com/docs/xls-pool-api.md) or the [alternate domain](https://xls.innovlab.cc/docs/xls-pool-api.md). Use the [Scruple mainnet implementation](https://github.com/scruple-money/scruple/tree/cdfa09f4f15dd4a365e2fd7685f5e944498e1061) when checking consensus behavior.
