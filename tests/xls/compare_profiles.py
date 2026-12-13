#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare XMRig and XMRig-XLS automatic CPU profiles without issuing work."""
import argparse
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile


def profile(binary, coin, topology, hint):
    env = os.environ.copy()
    env.pop('HWLOC_SYNTHETIC', None)
    if topology:
        env['HWLOC_SYNTHETIC'] = topology
    with socket.socket() as server, tempfile.TemporaryDirectory() as temp:
        server.bind(('127.0.0.1', 0))
        server.listen()
        server.settimeout(12)
        cfg = Path(temp) / 'config.json'
        cfg.write_text(json.dumps({
            'title': False, 'watch': False, 'colors': False, 'autosave': True,
            'cpu': {'enabled': True, 'max-threads-hint': hint},
            'randomx': {'wrmsr': False, 'rdmsr': False}, 'opencl': False, 'cuda': False,
            'pools': [{'url': '127.0.0.1:%d' % server.getsockname()[1], 'coin': coin,
                       'user': 'profile', 'pass': 'x'}]}))
        p = subprocess.Popen([str(binary), '-c', str(cfg)], cwd=temp, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            conn, _ = server.accept()
            with conn:
                conn.settimeout(7)
                hello = json.loads(conn.makefile('rb').readline())
                expect = 'mining.subscribe' if coin == 'xls' else 'login'
                assert hello['method'] == expect, hello.get('method')
                parsed = json.loads(cfg.read_text())
                assert parsed['donate-level'] == 1
                rx = parsed['cpu']['rx']
        finally:
            p.terminate()
            try:
                data = p.communicate(timeout=8)[0].decode(errors='replace')
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
                raise
        match = re.search(r'(\d+)C/(\d+)T NUMA:(\d+)', data)
        assert match, data[:600]
        return list(map(int, match.groups())), rx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    systems = [
        (1, 1, 1, 1, 2),
        (1, 1, 2, 2, 4),
        (1, 1, 4, 2, 8),
        (1, 1, 8, 2, 16),
        (1, 1, 8, 2, 32),
        (1, 2, 8, 2, 32),
        (1, 4, 8, 2, 32),
        (2, 4, 8, 2, 32),
        (2, 8, 8, 2, 32),
        (4, 2, 8, 2, 32),
    ]
    fixtures = [('local', '', None)]
    for nodes, caches, cores, smt, mib in systems:
        spec = 'node:%d l3:%d(size=%d) l2:%d(size=524288) core:1 pu:%d' % (
            nodes, caches, mib << 20, cores, smt)
        expected = nodes*caches*cores
        fixtures.append((spec, spec, [expected, expected*smt, nodes]))
    for name, spec, expected in fixtures:
        for hint in (100, 50):
            a = profile(args.reference.resolve(), 'monero', spec, hint)
            b = profile(args.candidate.resolve(), 'xls', spec, hint)
            assert a == b and a[1], (name, hint, a, b)
            if expected:
                assert a[0] == expected, (name, expected, a[0])
            print(json.dumps(dict(topology=name, actual=a[0], hint=hint, threads=len(a[1]),
                                  same_profile=True)), flush=True)


if __name__ == '__main__':
    main()
