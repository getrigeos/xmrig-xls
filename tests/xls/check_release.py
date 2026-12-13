#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate the release layout, the inner and outer manifests and CPU defaults."""
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest(raw):
    result = {}
    for line in raw.decode('ascii').splitlines():
        digest, name = re.fullmatch(r'([a-f0-9]{64}) [ *]([\w.-]+)', line).groups()
        assert name not in result and name not in ('.', '..')
        result[name] = digest
    return result


def unpack(path, directory):
    files = {}
    def add(key, raw):
        root, name = key.split('/', 1)
        assert directory == root and '/' not in name and '\\' not in name
        assert name not in files and name not in ('', '.', '..')
        files[name] = raw
    if path.suffix == '.zip':
        with zipfile.ZipFile(path) as z:
            for item in z.infolist():
                assert not item.is_dir()
                add(item.filename, z.read(item))
    else:
        with tarfile.open(path) as z:
            for item in z:
                if item.isdir():
                    assert item.name == directory
                    continue
                assert item.isfile()
                if item.name.endswith(('/xmrig-xls', '.sh')):
                    assert item.mode == 0o755
                add(item.name, z.extractfile(item).read())
    assert manifest(files.pop('SHA256SUMS')) == {k: sha(v) for k, v in files.items()}
    return files


def check(root):
    base = Path(__file__).resolve().parents[2]
    upstream = json.loads((base/'src/config.json').read_bytes())
    version = json.loads((base/'package.json').read_bytes())['version']
    archive_dir = 'xmrig-xls-' + version
    prefix = archive_dir + '-'
    platforms = ['linux-static-x64', 'jammy-x64', 'noble-x64', 'resolute-x64', 'macos-arm64', 'macos-x64']
    win = prefix + 'windows-gcc-x64.zip'
    hive = 'xmrig-xls-' + version.replace('-', '_') + '.tar.gz'
    inventory = manifest((root/'SHA256SUMS').read_bytes())
    assert set(inventory) == {prefix + s + '.tar.gz' for s in platforms} | {hive, win}
    assert set(inventory) | {'SHA256SUMS'} == {f.name for f in root.iterdir()}
    binaries = {}
    for name, digest in inventory.items():
        src = root/name
        assert sha(src.read_bytes()) == digest, name
        files = unpack(src, 'xmrig-xls' if name == hive else archive_dir)
        exe = 'xmrig-xls.exe' if name == win else 'xmrig-xls'
        assert version.encode() in files[exe]
        binaries[name] = sha(files[exe])
        expected = {exe, 'LICENSE', 'README.md', 'LICENSE-hwloc.txt', 'LICENSE-libuv.txt', 'LICENSE-OpenSSL.txt'}
        assert files['LICENSE'] == (base/'LICENSE').read_bytes()
        assert files['README.md'] == (base/'README.md').read_bytes()
        for suffix in ('innovpool.com', 'innovlab.cc'):
            for mode, port in [('pplns', 24043), ('solo', 24044)]:
                key = 'example-%s.%s.json' % (mode, suffix)
                expected.add(key)
                config = json.loads(files[key])
                pools = config.pop('pools')
                assert config == {k: v for k, v in upstream.items() if k != 'pools'}
                assert config['donate-level'] == 1 and len(pools) == 3
                assert [p['url'] for p in pools] == ['%s.%s:%d' % (host, suffix, port)
                                                      for host in ('fast-hk1', 'fast-hk2', 'hk')]
                for pool in pools:
                    assert pool['tls'] and pool['sni'] and pool['pass'] == 'x'
                    assert pool['coin'] == 'XLS' and pool['user'] == 'YOUR_XSL_ADDRESS.rig1'
        if name == hive:
            # HiveOS obtains the miner name and version from the final URL component.
            miner, package_version = name[:-len('.tar.gz')].rsplit('-', 1)
            assert miner == 'xmrig-xls' and package_version == version.replace('-', '_')
            values = files['h-manifest.conf'].decode('utf-8').splitlines()
            for key, value in [('CUSTOM_NAME', miner), ('CUSTOM_VERSION', package_version),
                               ('CUSTOM_CONFIG_FILENAME', '/hive/miners/custom/' + miner + '/config.json')]:
                assert [line for line in values if line.startswith(key + '=')] == [key + '=' + value]
            for part in ('h-manifest.conf', 'h-config.sh', 'h-run.sh', 'h-stats.sh', 'hive.py'):
                expected.add(part)
                assert files[part] == (base/'packaging/hiveos'/part).read_bytes()
        else:
            expected.add('config.json')
            assert files['config.json'] == files['example-pplns.innovpool.com.json']
        if name == win:
            for cmd in ('start.cmd', 'benchmark_1M.cmd', 'benchmark_10M.cmd'):
                expected.add(cmd)
                assert b'xmrig-xls.exe ' in files[cmd] and b'--submit' not in files[cmd]
        assert set(files) == expected
        print(name, binaries[name])
    assert binaries[hive] == binaries[prefix+'linux-static-x64.tar.gz']
    assert len(set(binaries.values())) == 7


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    check(Path(sys.argv[1]))
