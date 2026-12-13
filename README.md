# XMRig-XLS

A CPU miner for Scruple on InnovPool, based on [XMRig 6.27.0](https://github.com/xmrig/xmrig/tree/v6.27.0).
InnovPool labels the miner and pool **XLS**. The network asset and wallet use **XSL**.

[Download v6.27.0-xls.3](https://github.com/getrigeos/xmrig-xls/releases/tag/v6.27.0-xls.3) · [Start mining](https://xls.innovpool.com/#start) · [Alternate site](https://xls.innovlab.cc/#start) · [Build and tests](docs/xls/build.md)

## Quick start

Choose a CPU package below. Verify the archive against `SHA256SUMS` on the release page, then check the `SHA256SUMS` inside the extracted directory before editing the configuration. Public builds retain the upstream 1% developer donation. Pool fees are separate.

| Platform | Archive suffix | Notes |
| --- | --- | --- |
| Linux x64 | `linux-static-x64.tar.gz` | Portable CPU build with musl. No host glibc requirement. |
| Ubuntu x64 | `jammy-x64.tar.gz`, `noble-x64.tar.gz`, `resolute-x64.tar.gz` | Built on 22.04, 24.04 and 26.04 respectively. |
| Windows x64 | `windows-gcc-x64.zip` | MSYS2 UCRT64, no bundled kernel driver. Tested under Wine. |
| macOS 11+ | `macos-arm64.tar.gz`, `macos-x64.tar.gz` | Apple silicon and Intel. Ad-hoc code signatures. Intel build cross-compiled and inspected only. |
| HiveOS x64 | `xmrig-xls-6.27.0_xls.3.tar.gz` | Same executable as Linux static, with the Custom miner integration. |

Use TLS for every pool, including backups. XLS TLS connections send the pool hostname (SNI) and check the certificate chain and hostname before sending your login. Keep the machine clock and system CA certificates current. Linux and macOS use the system CA bundle and the Windows release uses the Windows root store. Set `SSL_CERT_FILE` only if you manage a separate trusted PEM bundle.

Replace `YOUR_XSL_ADDRESS` with the public mainnet address from your own wallet. Valid addresses start with `xsl1p` or `xsl1z`. Never give a miner a private key or recovery phrase.

For a saved configuration, edit all three wallet placeholders in `config.json`, then start `xmrig-xls` in that directory. The default is PPLNS over TLS. The CPU and RandomX sections match the XMRig 6.27.0 template. Leave the automatic settings in place for the first run. HiveOS supplies its own configuration.

### Linux and macOS

```sh
./xmrig-xls -4 -o stratum+ssl://fast-hk1.innovpool.com:24043 --coin=xls -u YOUR_XSL_ADDRESS.rig1 -p x -k
```

### Windows PowerShell

```powershell
.\xmrig-xls.exe -4 -o stratum+ssl://fast-hk1.innovpool.com:24043 --coin=xls -u YOUR_XSL_ADDRESS.rig1 -p x -k
```

For a different domain or SOLO, replace every wallet placeholder in the matching example JSON file. For example, run `./xmrig-xls -c example-pplns.innovpool.com.json` on Linux. The examples use the same payout mode for every backup. The miner chooses CPU threads automatically. The optional `-t` and `--randomx-mode=light` controls work as in XMRig. Light mode uses less memory and runs more slowly. For sustained performance compare the 15-minute local rate with accepted pool work over a longer window.

## Pool endpoints

| Mode | TLS | TCP |
| --- | --- | --- |
| PPLNS | stratum+ssl://fast-hk1.innovpool.com:24043 | stratum+tcp://fast-hk1.innovpool.com:24033 |
| SOLO | stratum+ssl://fast-hk1.innovpool.com:24044 | stratum+tcp://fast-hk1.innovpool.com:24034 |
| PPLNS | stratum+ssl://fast-hk1.innovlab.cc:24043 | stratum+tcp://fast-hk1.innovlab.cc:24033 |
| SOLO | stratum+ssl://fast-hk1.innovlab.cc:24044 | stratum+tcp://fast-hk1.innovlab.cc:24034 |

The [command generator](https://xls.innovpool.com/#start) lists the other regions. Use the dedicated SOLO ports for SOLO, including all backups. Set the password field to `x`. TLS encrypts traffic. XMRig also supports pinning the expected certificate with `--tls-fingerprint`.

## HiveOS

1. In the [pool guide](https://xls.innovpool.com/#start), select the payout mode, region and transport. Copy the HiveOS flight sheet or download its JSON file.
2. In HiveOS open Flight Sheets, use **Import from Clipboard** or the file import option, select a wallet for XLS with your XSL mainnet address, save and apply the sheet to a rig.
3. Check the worker name and accepted shares. The template uses `%WAL%.%WORKER_NAME%`. No wallet ID is embedded in the template.

For manual installation select Custom, miner name `xmrig-xls`, algorithm `randomx`, password `x` and the [HiveOS package](https://github.com/getrigeos/xmrig-xls/releases/download/v6.27.0-xls.3/xmrig-xls-6.27.0_xls.3.tar.gz). Put one pool URL per line. Use the same payout mode throughout. Leave extra configuration empty for automatic CPU detection. Supported overrides include `--threads=8`, `--cpu-max-threads-hint=75`, `--randomx-mode=light`, `--no-huge-pages`, `--randomx-no-numa` and `--randomx-wrmsr=-1`. The monitoring API is restricted to 127.0.0.1 on port 17888. HiveOS reports aggregate CPU hashrate and accepted/rejected shares.

## Local benchmark

Run `./xmrig-xls --bench=1M -a rx/0` and compare with the same benchmark in [XMRig v6.27.0](https://github.com/xmrig/xmrig/releases/tag/v6.27.0) on the same host. Use the same thread profile, memory settings and permissions. The benchmark tests the CPU kernel. A pool test with an accepted share also checks the XLS protocol. The Windows benchmark scripts run locally.

## Protocol and source

The miner supports the InnovPool Scruple Stratum protocol, including a 32-byte seed, 85-byte block header, 64-bit little-endian nonce, aligned job-specific ranges of 2³² nonces and a full 256-bit big-endian target. It verifies the compact network target and share difficulty before starting work. It uses XMRig's native RandomX CPU kernel. Select `--coin=xls`, `--coin=xsl` or `-a rx/0` with a Scruple address. The official wallet's WebSocket URL belongs to its native client.

The release source is available under [GPL-3.0-or-later](LICENSE). Copyright belongs to XMRig contributors and contributors to this fork. See [upstream](https://github.com/xmrig/xmrig) and [Scruple](https://github.com/scruple-money/scruple) for the original projects. The source package includes the build recipe and protocol tests.
