# SPDX-License-Identifier: GPL-3.0-or-later
"""Run with python3 tests/xls/test_xls.py. Optional XMRIG_XLS points at the built CPU miner."""
import json
import os
from pathlib import Path
import random
import runpy
import socket
import ssl
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'packaging/hiveos'))
import hive


def fixture_address(version=1):
    words = [version] + [0] * 52
    value = 1
    for w in [3, 3, 3, 0, 24, 19, 12] + words + [0] * 6:
        top = value >> 25
        value = ((value & 0x1ffffff) << 5) ^ w
        for i, mask in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)):
            if (top >> i) & 1:
                value ^= mask
    value ^= 0x2bc830a3
    return 'xsl1' + ''.join(hive.CHARSET[w] for w in words + [(value >> (5 * i)) & 31 for i in reversed(range(6))])


class TargetTests(unittest.TestCase):
    def test_consensus(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = str(Path(temp) / 'work')
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-Wall', '-Wextra', '-Werror',
                            '-I' + str(ROOT / 'src'), str(ROOT / 'tests/xls/work.cpp'), '-o', exe], check=True)
            subprocess.run([exe], check=True)
            rng = random.Random(17)
            cases = [(d, b) for d in (0, 1, 4096, 1000000000000, 1000000000001)
                     for b in (0, 0x01000001, 0x01800000, 0x02030201, 0x1d030721, 0x207fffff, 0x21010000)]
            cases += [(rng.randint(1, 10**12), (rng.randint(1, 32) << 24) | rng.randint(1, 0x7fffff))
                      for _ in range(100)]
            for diff, bits in cases:
                exp, mant = bits >> 24, bits & 0xffffff
                network = (mant << (8 * exp)) >> 24
                expected = 'invalid'
                if 0 < diff <= 10**12 and 0 < exp <= 32 and 0 < mant <= 0x7fffff and network:
                    expected = '%064x' % max(network, (2**256 - 1) // diff)
                got = subprocess.check_output([exe, str(diff), '%x' % bits]).decode().strip()
                self.assertEqual(got, expected, (diff, bits))


class HiveTests(unittest.TestCase):
    def test_package_name(self):
        package = runpy.run_path(str(ROOT / 'packaging/build-release.py'))['hive_package']
        version = json.loads((ROOT / 'package.json').read_text())['version']
        manifest = (ROOT / 'packaging/hiveos/h-manifest.conf').read_text()
        name = package(version, manifest)
        self.assertEqual(name, 'xmrig-xls-' + version.replace('-', '_') + '.tar.gz')
        miner, detected = name[:-len('.tar.gz')].rsplit('-', 1)
        self.assertEqual(miner, 'xmrig-xls')
        self.assertEqual(detected, version.replace('-', '_'))
        self.assertNotIn('-', detected)
        for bad in (manifest.replace('CUSTOM_NAME=xmrig-xls', 'CUSTOM_NAME=xmrig'),
                    manifest.replace('CUSTOM_VERSION=', 'CUSTOM_VERSION=wrong-'),
                    manifest.replace('/custom/xmrig-xls/', '/custom/xmrig/'),
                    manifest + '\nCUSTOM_NAME=second\n',
                    manifest + '\nexport CUSTOM_VERSION=second\n'):
            with self.assertRaises(ValueError):
                package(version, bad)
        for invalid in ('../build', '6.27.0 xls', '6.27.0?download=1', ''):
            with self.assertRaises(ValueError):
                package(invalid, manifest)

    def test_hive(self):
        for domain in ('innovpool.com', 'innovlab.cc'):
            for port, (mode, tls) in hive.CHANNELS.items():
                urls = '\n'.join('stratum+%s://%s.%s:%d' % ('ssl' if tls else 'tcp', host, domain, port)
                                 for host in ('fast-hk1', 'fast-hk2', 'hk'))
                for version in (1, 2):
                    env = dict(CUSTOM_URL=urls, CUSTOM_TEMPLATE='%WAL%.%WORKER_NAME%',
                               WORKER_NAME='rig 07', WAL=fixture_address(version), CUSTOM_PASS='x',
                               CUSTOM_USER_CONFIG='--threads=1 --randomx-no-numa')
                    cfg = hive.configure(env)
                    self.assertEqual(cfg['cpu']['rx'], [-1])
                    self.assertEqual(cfg['donate-level'], 1)
                    self.assertEqual(len(cfg['pools']), 3)
                    self.assertEqual(cfg['http']['host'], '127.0.0.1')
                    for pool in cfg['pools']:
                        self.assertEqual(pool['user'], env['WAL'] + '.rig-07')
                        self.assertTrue(pool['url'].endswith('.%s:%d' % (domain, port)))
                        self.assertEqual(pool['tls'], tls)
                        self.assertEqual(pool['pass'], 'x')
                    with self.assertRaises(ValueError):
                        hive.configure(dict(env, CUSTOM_USER_CONFIG='--threads=0'))
                    with self.assertRaises(ValueError):
                        hive.configure(dict(env, CUSTOM_USER_CONFIG='$(echo a)'))
                    with self.assertRaises(ValueError):
                        hive.configure(dict(env, CUSTOM_URL=urls + '\nhk.innovpool.com:' + ('24044' if mode == 'pplns' else '24043')))
                    with self.assertRaises(ValueError):
                        hive.configure(dict(env, WAL=fixture_address(version)[:-1] + 'b'))

    def test_agent(self):
        khs, stats = hive.hive_sample(dict(version='6.27.0-xls.3', algo='rx/0', uptime=9,
                                            hashrate={'total': [76019.9]}, results={'shares_good': 7, 'shares_total': 8})).split(' ', 1)
        self.assertAlmostEqual(float(khs), 76.0199)
        self.assertEqual(json.loads(stats)['ar'], [7, 1])


@unittest.skipUnless(os.getenv('XMRIG_XLS'), 'Set XMRIG_XLS to run the loopback protocol test')
class WireTests(unittest.TestCase):
    def test_tls_identity(self):
        binary = str(Path(os.environ['XMRIG_XLS']).resolve())
        with tempfile.TemporaryDirectory() as temp:
            def certificate(name):
                key, crt = (str(Path(temp) / (name + ext)) for ext in ('.key', '.crt'))
                subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                                '-keyout', key, '-out', crt, '-days', '1', '-subj', '/CN=' + name,
                                '-addext', 'subjectAltName=DNS:' + name], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return crt, key

            localhost = certificate('localhost')
            other = certificate('other.invalid')
            for cert, trust, valid in [(localhost, localhost, True), (other, other, False), (localhost, other, False)]:
                with self.subTest(cert=cert[0], trust=trust[0]), socket.socket() as server:
                    names = []
                    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                    context.load_cert_chain(*cert)
                    context.set_servername_callback(lambda sock, name, ctx: names.append(name))
                    server.bind(('127.0.0.1', 0))
                    server.listen()
                    server.settimeout(12)
                    miner = subprocess.Popen([binary, '-4', '-o', 'stratum+ssl://localhost:%d' % server.getsockname()[1],
                                              '--coin=xls', '-u', fixture_address() + '.tls', '-p', 'x',
                                              '-t', '1', '--randomx-mode=light', '--no-huge-pages',
                                              '--randomx-wrmsr=-1', '--no-color', '--no-title'], cwd=temp,
                                             env=dict(os.environ, SSL_CERT_FILE=trust[0]), stdin=subprocess.DEVNULL,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
                    try:
                        conn, _ = server.accept()
                        conn.settimeout(8)
                        with conn:
                            if valid:
                                with context.wrap_socket(conn, server_side=True) as tls, tls.makefile('rb') as reader:
                                    self.assertEqual(json.loads(reader.readline())['method'], 'mining.subscribe')
                            else:
                                with self.assertRaises((ssl.SSLError, ConnectionResetError)):
                                    with context.wrap_socket(conn, server_side=True):
                                        self.fail('miner accepted an untrusted or mismatched certificate')
                        self.assertEqual(names, ['localhost'])
                    finally:
                        miner.terminate()
                        try:
                            miner.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            miner.kill()
                            miner.wait()

    def test_wire(self):
        binary = str(Path(os.environ['XMRIG_XLS']).resolve())
        with socket.socket() as server, tempfile.TemporaryDirectory() as temp:
            server.bind(('127.0.0.1', 0))
            server.listen()
            server.settimeout(15)
            user = fixture_address() + '.unit'
            miner = subprocess.Popen([binary, '-o', '127.0.0.1:%d' % server.getsockname()[1], '--coin=xls',
                                      '-u', user, '-p', 'x', '-t', '1', '--randomx-mode=light',
                                      '--randomx-no-numa', '--no-huge-pages', '--randomx-wrmsr=-1',
                                      '--no-color', '--no-title'], cwd=temp, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
            try:
                conn, _ = server.accept()
                conn.settimeout(45)
                with conn, conn.makefile('rb') as reader:
                    def send(**data):
                        conn.sendall((json.dumps(data) + '\n').encode())
                    sub = json.loads(reader.readline())
                    self.assertEqual(sub['method'], 'mining.subscribe')
                    send(id=sub['id'], error=None, result=[[], '00000001', 4])
                    auth = json.loads(reader.readline())
                    self.assertEqual(auth['method'], 'mining.authorize')
                    self.assertEqual(auth['params'], [user, 'x'])
                    send(id=auth['id'], error=None, result=True)
                    first = 0xfedcba9800000000
                    diff = 32
                    raw = b'\x01' + bytes(range(72)) + bytes.fromhex('2107031d') + first.to_bytes(8, 'little')
                    send(id=None, method='mining.set_difficulty', params=[0.125])
                    send(id=None, method='mining.notify', params=['unit', raw.hex(), '7a'*32,
                         0x1d030721, '%016x' % first, '%016x' % (first + 2**32 - 1), True, diff,
                         '%064x' % ((2**256 - 1)//diff)])
                    share = json.loads(reader.readline())
                    self.assertEqual(share['method'], 'mining.submit')
                    login, job, nonce, digest = share['params']
                    self.assertEqual((login, job), (user, 'unit'))
                    self.assertEqual((len(nonce), len(digest)), (16, 64))
                    self.assertTrue(first <= int(nonce, 16) < first + 2**32)
                    self.assertLessEqual(int(digest, 16), (2**256 - 1)//diff)
                    send(id=share['id'], result=True, error=None)
            finally:
                miner.terminate()
                try:
                    miner.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    miner.kill()
                    miner.wait()


if __name__ == '__main__':
    unittest.main()
