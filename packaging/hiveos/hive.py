# SPDX-License-Identifier: GPL-3.0-or-later
"""HiveOS integration for the CPU-only XMRig-XLS package."""
import http.client
import json
import math
import os
from pathlib import Path
import re
import shlex
import sys
import tempfile
from urllib.parse import urlsplit

API_PORT = 17888
CHARSET = 'qpzry9x8gf2tvdw0s3jn54khce6mua7l'
CHANNELS = {24033: ('pplns', False), 24043: ('pplns', True),
            24034: ('solo', False), 24044: ('solo', True)}


def require(test, message):
    if not test:
        raise ValueError(message)


def valid_wallet(wallet):
    """Scruple mainnet Bech32m, 32-byte canonical representation."""
    if len(wallet) != 63 or wallet[:5] not in ('xsl1p', 'xsl1z'):
        return False
    words = [CHARSET.find(c) for c in wallet[4:]]
    if -1 in words or (words[52] & 15):
        return False
    check = 1
    for w in [ord(c) >> 5 for c in 'xsl'] + [0] + [ord(c) & 31 for c in 'xsl'] + words:
        top = check >> 25
        check = ((check & 0x1ffffff) << 5) ^ w
        for i, v in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)):
            if (top >> i) & 1:
                check ^= v
    return check == 0x2bc830a3


def login(env):
    name = env.get('WORKER_NAME') or env.get('RIG_NAME') or 'rig'
    template = (env.get('CUSTOM_TEMPLATE') or '%WAL%.%WORKER_NAME%').strip()
    template = template.replace('%WAL%', env.get('WAL', '')).replace('%WORKER_NAME%', name)
    wallet, _, worker = template.partition('.')
    require(valid_wallet(wallet), 'Select a valid Scruple mainnet wallet in the flight sheet')
    worker = re.sub(r'[^A-Za-z0-9_-]+', '-', worker or name)[:32]
    return wallet + '.' + worker


def pools(urls, user, password):
    require(password in ('', 'x'), 'Set the password to x and select the dedicated payout port')
    endpoints = [s for s in re.split(r'[\s,;]+', urls.strip()) if s]
    require(1 <= len(endpoints) <= 10, 'Enter one to ten pool URLs')
    result, seen, mode = [], set(), None
    for raw in endpoints:
        u = urlsplit(raw if '://' in raw else '//' + raw)
        host, port = u.hostname, u.port
        require(host and re.fullmatch(r'[a-zA-Z0-9]([a-zA-Z0-9.-]*[a-zA-Z0-9])?', host)
                and not u.path.strip('/') and not u.username and not u.password
                and not u.query and not u.fragment and port in CHANNELS, 'Invalid InnovPool host or port')
        current, tls = CHANNELS[port]
        require(not mode or current == mode, 'Backups must use the same payout mode')
        require(u.scheme in ('', 'stratum+ssl' if tls else 'stratum+tcp'),
                'Stratum scheme does not match the selected port')
        mode = current
        url = '%s:%d' % (host, port)
        if url in seen:
            continue
        seen.add(url)
        result.append({'coin': 'XLS', 'algo': 'rx/0', 'url': url, 'user': user, 'pass': 'x',
                       'keepalive': True, 'tls': tls, 'sni': tls, 'enabled': True, 'nicehash': False})
    return result


def configure(env):
    config = {
        'autosave': False, 'colors': False, 'background': False, 'title': False,
        'http': {'enabled': True, 'host': '127.0.0.1', 'port': API_PORT, 'restricted': True},
        'dns': {'ip_version': 4, 'ttl': 90},
        'cpu': {'enabled': True, 'huge-pages': True, 'max-threads-hint': 100},
        'randomx': {'numa': True, 'mode': 'auto'},
        'cuda': False, 'opencl': False, 'donate-level': 1, 'donate-over-proxy': 0,
        'print-time': 30, 'retries': 2, 'retry-pause': 2,
        'pools': pools(env.get('CUSTOM_URL', ''), login(env), env.get('CUSTOM_PASS', 'x'))
    }
    # No eval and no shell expansion. Only explicitly supported CPU controls.
    args = iter(shlex.split(env.get('CUSTOM_USER_CONFIG', '')))
    for arg in args:
        key, eq, value = arg.partition('=')
        if key in ('--threads', '-t', '--cpu-max-threads-hint'):
            value = value if eq else next(args, '')
            require(re.fullmatch(r'[0-9]{1,4}', value), 'Expected an integer CPU setting')
            n = int(value)
            if key == '--cpu-max-threads-hint':
                require(1 <= n <= 100, 'CPU percentage must be 1 to 100')
                config['cpu']['max-threads-hint'] = n
            else:
                require(1 <= n <= (os.cpu_count() or 1), 'Invalid CPU thread count')
                config['cpu']['rx'] = [-1] * n
        elif arg == '--no-huge-pages':
            config['cpu']['huge-pages'] = False
        elif arg == '--randomx-wrmsr=-1':
            config['randomx']['wrmsr'] = False
        elif arg == '--randomx-no-numa':
            config['randomx']['numa'] = False
        elif key == '--randomx-mode' and value in ('auto', 'light', 'fast'):
            config['randomx']['mode'] = value
        else:
            raise ValueError('Unsupported extra setting. See the XMRig-XLS HiveOS guide')
    return config


def write_config(env):
    config = configure(env)
    dest = Path(env['CUSTOM_CONFIG_FILENAME'])
    dest.parent.mkdir(exist_ok=True, parents=True)
    tmp = tempfile.NamedTemporaryFile(mode='w', dir=str(dest.parent), delete=False)
    try:
        with tmp:
            json.dump(config, tmp, indent=2)
            tmp.write('\n')
        os.replace(tmp.name, str(dest))
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)


def hive_sample(info):
    require(info.get('algo') == 'rx/0' and '-xls.' in info.get('version', ''), 'No XLS worker')
    rate = info['hashrate']['total'][0] or 0
    require(isinstance(rate, (int, float)) and math.isfinite(rate) and rate >= 0, 'Invalid rate')
    accepted = int(info['results']['shares_good'])
    rejected = int(info['results']['shares_total']) - accepted
    return '%.6f %s' % (rate / 1000, json.dumps({
        'hs': [rate], 'hs_units': 'hs', 'ar': [accepted, rejected], 'algo': 'randomx',
        'ver': info['version'], 'uptime': int(info['uptime']),
        'temp': [], 'fan': [], 'bus_numbers': []
    }, separators=(',', ':')))


def stats():
    conn = http.client.HTTPConnection('127.0.0.1', API_PORT, timeout=2)
    try:
        conn.request('GET', '/2/summary')
        response = conn.getresponse()
        require(response.status == 200, 'Miner API unavailable')
        return hive_sample(json.loads(response.read(262144).decode('utf-8')))
    finally:
        conn.close()


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['configure']:
            write_config(os.environ)
        elif sys.argv[1:] == ['stats']:
            print(stats())
        else:
            raise ValueError('Expected configure or stats')
    except ValueError as e:
        print('XMRig-XLS:', e, file=sys.stderr)
        sys.exit(1)
    except (OSError, KeyError, TypeError, http.client.HTTPException):
        print('XMRig-XLS configuration or local miner API unavailable', file=sys.stderr)
        sys.exit(1)
