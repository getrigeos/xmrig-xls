#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pack the public Linux, HiveOS and Windows releases without copying local configurations."""
import argparse
import hashlib
import io
import gzip
import json
from pathlib import Path
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = '6.27.0-xls.1'
HIVE = VERSION.replace('-', '_')
STAMP = 1797120000
BASE = 'xmrig-xls-' + VERSION


def digest(data):
    return hashlib.sha256(data).hexdigest()


def example(domain, mode):
    port = 24044 if mode == 'solo' else 24043
    return (json.dumps({
        'autosave': False, 'background': False,
        'dns': {'ip_version': 4, 'ttl': 90},
        'randomx': {'mode': 'auto', 'numa': True}, 'cpu': {'enabled': True, 'huge-pages': True},
        'opencl': False, 'cuda': False, 'donate-level': 1, 'donate-over-proxy': 0,
        'pools': [{'coin': 'XLS', 'url': '%s.%s:%d' % (host, domain, port), 'tls': True, 'sni': True,
                   'user': 'YOUR_XSL_ADDRESS.rig1', 'pass': 'x', 'keepalive': True}
                  for host in ('fast-hk1', 'fast-hk2', 'hk')],
        'retries': 2, 'retry-pause': 2
    }, indent=2) + '\n').encode()


def tarball(files):
    buf = io.BytesIO()
    with gzip.GzipFile(filename='', fileobj=buf, mode='wb', mtime=STAMP, compresslevel=9) as gz:
        with tarfile.open(fileobj=gz, mode='w', format=tarfile.GNU_FORMAT) as archive:
            folder = tarfile.TarInfo('xmrig-xls')
            folder.mode = 0o755
            folder.mtime = STAMP
            folder.type = tarfile.DIRTYPE
            archive.addfile(folder)
            for name, raw in sorted(files.items()):
                item = tarfile.TarInfo('xmrig-xls/' + name)
                item.mode = 0o755 if name.endswith('.sh') or name == 'xmrig-xls' else 0o644
                item.size = len(raw)
                item.mtime = STAMP
                archive.addfile(item, io.BytesIO(raw))
    return buf.getvalue()


def windows_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo('xmrig-xls/' + name, (2026, 12, 13, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', type=Path, required=True)
    parser.add_argument('--windows', type=Path, required=True)
    parser.add_argument('--deps', type=Path, required=True, help='Directory containing unpacked dependency sources')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    linux, win = args.linux.read_bytes(), args.windows.read_bytes()
    if not linux.startswith(b'\x7fELF\x02') or not win.startswith(b'MZ'):
        raise SystemExit('Invalid platform binaries')
    files = {
        'LICENSE': (ROOT / 'LICENSE').read_bytes(),
        'README.md': (ROOT / 'README.md').read_bytes(),
        'LICENSE-hwloc.txt': (args.deps / 'hwloc-2.15.0/COPYING').read_bytes(),
        'LICENSE-libuv.txt': (args.deps / 'libuv-v1.53.0/LICENSE').read_bytes(),
        'LICENSE-OpenSSL.txt': (args.deps / 'openssl-3.5.9/LICENSE.txt').read_bytes()
    }
    for domain in ('innovpool.com', 'innovlab.cc'):
        for mode in ('pplns', 'solo'):
            files['example-%s.%s.json' % (mode, domain)] = example(domain, mode)
    posix = dict(files, **{'xmrig-xls': linux})
    hive = posix.copy()
    for name in ('h-manifest.conf', 'h-config.sh', 'h-run.sh', 'h-stats.sh', 'hive.py'):
        hive[name] = (ROOT / 'packaging/hiveos' / name).read_bytes()
    if ('CUSTOM_VERSION=' + HIVE + '\n').encode() not in hive['h-manifest.conf']:
        raise SystemExit('HiveOS version mismatch')
    artifacts = {
        BASE + '-linux-x64.tar.gz': tarball(posix),
        'xmrig-xls-' + HIVE + '.tar.gz': tarball(hive),
        BASE + '-windows-x64.zip': windows_zip(dict(files, **{'xmrig-xls.exe': win}))
    }
    for name, data in artifacts.items():
        (out / name).write_bytes(data)
    (out / 'SHA256SUMS.txt').write_text(''.join(
        digest(raw) + '  ' + name + '\n' for name, raw in sorted(artifacts.items())), encoding='ascii')


if __name__ == '__main__':
    main()
