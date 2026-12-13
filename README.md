# XMRig-XLS

A CPU miner for Scruple on InnovPool, based on [XMRig 6.27.0](https://github.com/xmrig/xmrig/tree/v6.27.0).
InnovPool labels the miner and pool **XLS**. The network asset and wallet use **XSL**.

[Download v6.27.0-xls.2](https://github.com/getrigeos/xmrig-xls/releases/tag/v6.27.0-xls.2) · [Start mining](https://xls.innovpool.com/#start) · [Alternate site](https://xls.innovlab.cc/#start) · [Build and tests](docs/xls/build.md)

## Quick start

Choose a package from the release and compare its SHA-256 hash with `SHA256SUMS.txt`. Linux requires x86-64 and glibc 2.29 or later. Windows x64 is packaged without a kernel driver. The public build keeps the upstream 1% developer donation. Pool fees are separate and shown on the pool site.

Use TLS for every pool, including backups. XLS TLS connections send the pool hostname (SNI) and check the certificate chain and hostname before sending your login. Keep the machine clock and system CA certificates current. Linux uses the system CA bundle and the Windows release uses the Windows root store. Set `SSL_CERT_FILE` only if you manage a separate trusted PEM bundle.

Replace `YOUR_XSL_ADDRESS` with the public mainnet address from your own wallet. Valid addresses start with `xsl1p` or `xsl1z`. Never give a miner a private key or recovery phrase.

### Linux

```sh
./xmrig-xls -4 -o stratum+ssl://fast-hk1.innovpool.com:24043 --coin=xls -u YOUR_XSL_ADDRESS.rig1 -p x -k
```

### Windows PowerShell

```powershell
.\xmrig-xls.exe -4 -o stratum+ssl://fast-hk1.innovpool.com:24043 --coin=xls -u YOUR_XSL_ADDRESS.rig1 -p x -k
```

To use automatic failover, edit every wallet placeholder in one of the four example JSON files. For example, run `./xmrig-xls -c example-pplns.innovpool.com.json` on Linux. The examples use the same payout mode for every backup. The miner chooses CPU threads automatically. Use `-t 8` to set a limit or `--randomx-mode=light` on memory-constrained machines. For sustained performance compare the 15-minute local rate with accepted pool work over a longer window.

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

For manual installation select Custom, miner name `xmrig-xls`, algorithm `randomx`, password `x` and the [HiveOS package](https://github.com/getrigeos/xmrig-xls/releases/download/v6.27.0-xls.2/xmrig-xls-6.27.0_xls.2.tar.gz). Put one pool URL per line. Use the same payout mode throughout. Leave extra configuration empty for automatic CPU detection. Supported overrides include `--threads=8`, `--cpu-max-threads-hint=75`, `--randomx-mode=light`, `--no-huge-pages`, `--randomx-no-numa` and `--randomx-wrmsr=-1`. The monitoring API is restricted to 127.0.0.1 on port 17888. HiveOS reports aggregate CPU hashrate and accepted/rejected shares.

## Protocol and source

The miner supports the InnovPool Scruple Stratum protocol, including a 32-byte seed, 85-byte block header, 64-bit little-endian nonce, aligned job-specific ranges of 2³² nonces and a full 256-bit big-endian target. It verifies the compact network target and share difficulty before starting work. It uses XMRig's native RandomX CPU kernel. Select `--coin=xls`, `--coin=xsl` or `-a rx/0` with a Scruple address. The official wallet's WebSocket URL belongs to its native client.

The release source is available under [GPL-3.0-or-later](LICENSE). Copyright belongs to XMRig contributors and contributors to this fork. See [upstream](https://github.com/xmrig/xmrig) and [Scruple](https://github.com/scruple-money/scruple) for the original projects. The source package includes the build recipe and protocol tests.
