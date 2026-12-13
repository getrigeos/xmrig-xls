#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Package versioned CPU builds without reading any user configuration."""
import argparse
import gzip
import hashlib
import io
import json
import re
from pathlib import Path
import struct
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT / 'package.json').read_bytes())['version']
BASE = 'xmrig-xls-' + VERSION
HIVE_NAME = 'xmrig-xls'
STAMP = 1797120000
LINUX = ('linux-static-x64', 'jammy-x64', 'noble-x64', 'resolute-x64')
MAC = ('macos-arm64', 'macos-x64')
WINDOWS = 'windows-gcc-x64'
TARGETS = LINUX + MAC + (WINDOWS,)


def hive_package(version, manifest):
    """Match HiveOS custom-get and h-config.sh, which split at the last hyphen."""
    package_version = version.replace('-', '_')
    if not re.fullmatch(r'[0-9][A-Za-z0-9._]*', package_version):
        raise ValueError('Unexpected XMRig-XLS release version')
    archive = HIVE_NAME + '-' + package_version + '.tar.gz'
    name, separator, detected = archive[:-7].rpartition('-')
    if not separator or name != HIVE_NAME or detected != package_version:
        raise ValueError('HiveOS cannot detect the expected miner and version')
    expected = {
        'CUSTOM_NAME': name,
        'CUSTOM_VERSION': detected,
        'CUSTOM_CONFIG_FILENAME': '/hive/miners/custom/' + name + '/config.json',
    }
    for key, value in expected.items():
        entries = [line.strip() for line in manifest.splitlines()
                   if re.match(r'^\s*(?:export\s+)?' + key + r'\s*=', line)]
        if entries != [key + '=' + value]:
            raise ValueError('HiveOS manifest must set ' + key + '=' + value + ' exactly once')
    return archive


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sums(files, marker=' '):
    return ''.join(digest(data) + ' ' + marker + name + '\n'
                   for name, data in sorted(files.items())).encode('ascii')


def example(domain, mode):
    # In particular, keep the upstream randomx and cpu sections intact.
    cfg = json.loads((ROOT / 'src/config.json').read_bytes())
    ref = cfg['pools'][0]
    port = 24044 if mode == 'solo' else 24043
    cfg['pools'] = [dict(ref, coin='XLS', url='%s.%s:%d' % (host, domain, port), tls=True,
                         sni=True, user='YOUR_XSL_ADDRESS.rig1', keepalive=True)
                    for host in ('fast-hk1', 'fast-hk2', 'hk')]
    return (json.dumps(cfg, indent=4) + '\n').encode()


def tarball(folder, files):
    buf = io.BytesIO()
    with gzip.GzipFile(filename='', fileobj=buf, mode='wb', mtime=STAMP, compresslevel=9) as gz:
        with tarfile.open(fileobj=gz, mode='w', format=tarfile.GNU_FORMAT) as archive:
            directory = tarfile.TarInfo(folder)
            directory.type, directory.mode, directory.mtime = tarfile.DIRTYPE, 0o755, STAMP
            archive.addfile(directory)
            for name, raw in sorted(files.items()):
                item = tarfile.TarInfo(folder + '/' + name)
                item.mode = 0o755 if name.endswith('.sh') or name == 'xmrig-xls' else 0o644
                item.size, item.mtime = len(raw), STAMP
                archive.addfile(item, io.BytesIO(raw))
    return buf.getvalue()


def windows_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo(BASE + '/' + name, (2026, 12, 13, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    return buf.getvalue()


def binary(root, target):
    name = 'xmrig-xls.exe' if target == WINDOWS else 'xmrig-xls'
    data = (root / target / name).read_bytes()
    if target == WINDOWS:
        pe = struct.unpack_from('<I', data, 60)[0]
        ok = data.startswith(b'MZ') and data[pe:pe+6] == b'PE\0\0\x64\x86'
    elif target in LINUX:
        ok = data.startswith(b'\x7fELF\x02\x01') and data[18:20] == b'\x3e\x00'
        off = struct.unpack_from('<Q', data, 32)[0]
        size, count = struct.unpack_from('<HH', data, 54)
        interp = any(struct.unpack_from('<I', data, off+i*size)[0] == 3 for i in range(count))
        ok = ok and interp == (target != 'linux-static-x64')
    else:
        cpu = 0x0100000c if target.endswith('arm64') else 0x01000007
        ok = struct.unpack_from('<II', data) == (0xfeedfacf, cpu)
    if not ok or VERSION.encode() not in data:
        raise ValueError('Invalid binary for ' + target)
    return name, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True, help='One subdirectory per release target')
    parser.add_argument('--deps', type=Path, required=True, help='Unpacked libuv, hwloc and OpenSSL sources')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if ('"' + VERSION + '"') not in (ROOT/'src/version.h').read_text():
        parser.error('Source version mismatch')
    if any(('k%sDonateLevel = 1;' % k) not in (ROOT/'src/donate.h').read_text() for k in ('Default', 'Minimum')):
        parser.error('Only the public build may be packaged')
    try:
        hive_archive = hive_package(VERSION, (ROOT / 'packaging/hiveos/h-manifest.conf').read_text())
    except ValueError as exc:
        parser.error(str(exc))
    files = {
        'LICENSE': (ROOT / 'LICENSE').read_bytes(),
        'README.md': (ROOT / 'README.md').read_bytes(),
        'LICENSE-hwloc.txt': (args.deps / 'hwloc-2.15.0/COPYING').read_bytes(),
        'LICENSE-libuv.txt': (args.deps / 'libuv-v1.53.0/LICENSE').read_bytes(),
        'LICENSE-OpenSSL.txt': (args.deps / 'openssl-3.5.9/LICENSE.txt').read_bytes(),
    }
    for domain in ('innovpool.com', 'innovlab.cc'):
        for mode in ('pplns', 'solo'):
            files['example-%s.%s.json' % (mode, domain)] = example(domain, mode)
    artifacts = {}
    for target in TARGETS:
        contents = files.copy()
        name, raw = binary(args.input, target)
        contents[name] = raw
        contents['config.json'] = files['example-pplns.innovpool.com.json']
        if target == WINDOWS:
            for script, opts in [('start', '-c config.json'), ('benchmark_1M', '--bench=1M'),
                                 ('benchmark_10M', '--bench=10M')]:
                contents[script + '.cmd'] = ('@echo off\r\ncd /d "%~dp0"\r\nxmrig-xls.exe '
                                             + opts + '\r\npause\r\n').encode('ascii')
        contents['SHA256SUMS'] = sums(contents)
        if target == WINDOWS:
            artifacts[BASE + '-' + target + '.zip'] = windows_zip(contents)
        else:
            artifacts[BASE + '-' + target + '.tar.gz'] = tarball(BASE, contents)
        if target == 'linux-static-x64':
            # HiveOS expects an unversioned root and creates config.json itself.
            hive = dict(files, **{name: raw})
            for entry in ('h-manifest.conf', 'h-config.sh', 'h-run.sh', 'h-stats.sh', 'hive.py'):
                hive[entry] = (ROOT / 'packaging/hiveos' / entry).read_bytes()
            hive['SHA256SUMS'] = sums(hive)
            artifacts[hive_archive] = tarball(HIVE_NAME, hive)
    args.out.mkdir(exist_ok=True, parents=True)
    for name, data in artifacts.items():
        (args.out / name).write_bytes(data)
    (args.out / 'SHA256SUMS').write_bytes(sums(artifacts, '*'))


if __name__ == '__main__':
    main()
