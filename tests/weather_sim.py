# SPDX-License-Identifier: GPL-3.0-only
"""Put WeatherSim before GatewaySim. Set own.weather to a SCENES entry.
Run python tests/weather_sim.py build/weather-test before the test build.
Add -DWEATHER_ROOTS='"../build/weather-test/roots.h"' to OWN_CFLAGS only
for that build. Set WEATHER_CERTS if running from another directory.
For 'end', stop the app after the 'weather waiting' line.
"""
import os
from pathlib import Path
import re
import ssl
import struct
import subprocess
import sys
import threading

SCENES = ('answer', 'names', 'blocked', 'reset', 'wrong-name', 'expired', 'untrusted',
          '429', '500', 'chunked', 'short', 'large', 'silent', 'end')
SOCKET = 0x7201
HOST = 'api.open-meteo.com'
BODY = (b'{"current":{"time":1798530300,"temperature_2m":6.6,"weather_code":3,"cloud_cover":100},'
        b'"daily":{"sunrise":[1798528632,1798615033],"sunset":[1798556380,1798642836]}}')


def certificates(directory):
    """Make throwaway CAs. Only the public key of the first enters the test build."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)

    def openssl(*args):
        return subprocess.check_output(['openssl', *args], cwd=directory)

    for ca in ('trusted', 'other'):
        openssl('req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:P-256',
                '-nodes', '-subj', '/CN=Weather Test', '-days', '3650', '-keyout', ca + '.key',
                '-out', ca + '.pem', '-addext', 'basicConstraints=critical,CA:TRUE')
    # A single UTF8String CN. Check the encoding against the actual certificate.
    dn = bytes.fromhex('30173115301306035504030c0c') + b'Weather Test'
    der = openssl('x509', '-in', 'trusted.pem', '-outform', 'DER')
    if dn not in der:
        raise ValueError('unexpected test CA name encoding')
    point = openssl('pkey', '-in', 'trusted.key', '-pubout', '-outform', 'DER')[-65:]
    (directory / 'roots.h').write_text(
        'static unsigned char dn[] = {' + ','.join(map(str, dn)) + '};\n'
        'static unsigned char point[] = {' + ','.join(map(str, point)) + '};\n'
        'static const br_x509_trust_anchor roots[] = {\n'
        '  { { dn, sizeof dn }, BR_X509_TA_CA, { BR_KEYTYPE_EC,\n'
        '    { .ec = { BR_EC_secp256r1, point, sizeof point } } } }\n};\n')
    (directory / 'index').write_text('')
    (directory / 'serial').write_text('01\n')
    (directory / 'index.attr').write_text('unique_subject = no\n')
    for scene in ('answer', 'wrong-name', 'expired', 'untrusted'):
        name = 'elsewhere.invalid' if scene == 'wrong-name' else HOST
        ca = 'other' if scene == 'untrusted' else 'trusted'
        end = '020101000000Z' if scene == 'expired' else '491231235959Z'
        (directory / 'ca.conf').write_text(
            '[ca]\ndefault_ca=issuer\n[issuer]\ndatabase=index\nserial=serial\nnew_certs_dir=.\n'
            'default_md=sha256\npolicy=policy\n[policy]\ncommonName=supplied\n'
            f'[server]\nsubjectAltName=DNS:{name}\nbasicConstraints=CA:FALSE\n'
            'keyUsage=digitalSignature\nextendedKeyUsage=serverAuth\n')
        openssl('req', '-new', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:P-256', '-nodes',
                '-subj', '/CN=' + name, '-keyout', scene + '.key', '-out', 'leaf.csr')
        openssl('ca', '-batch', '-config', 'ca.conf', '-cert', ca + '.pem', '-keyfile', ca + '.key',
                '-extensions', 'server', '-startdate', '010101000000Z', '-enddate', end,
                '-in', 'leaf.csr', '-notext', '-out', scene + '.pem')


def response(scene):
    if scene in ('429', '500'):
        return f'HTTP/1.1 {scene} Error\r\nContent-Length: 0\r\n\r\n'.encode()
    if scene == 'chunked':
        return (b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n' +
                b''.join(b'1\r\n%c\r\n' % c for c in BODY) + b'0\r\n\r\n')
    body = BODY.ljust(9216) if scene == 'large' else BODY
    head = b'HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n' % len(body)
    return head + (body[:-1] if scene == 'short' else body)


class Server:
    def __init__(self, directory, scene):
        self.scene = scene
        cert = scene if scene in ('wrong-name', 'expired', 'untrusted') else 'answer'
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(directory / (cert + '.pem'), directory / (cert + '.key'))
        context.sni_callback = self.sni
        self.incoming, self.outgoing = ssl.MemoryBIO(), ssl.MemoryBIO()
        self.tls = context.wrap_bio(self.incoming, self.outgoing, server_side=True)
        self.request = b''
        self.sent = False

    def sni(self, connection, name, context):
        if name != HOST:
            return ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME
        return None

    def receive(self, data):
        self.incoming.write(data)
        try:
            self.tls.do_handshake()
            self.request += self.tls.read()
        except ssl.SSLWantReadError:
            return
        except ssl.SSLError:
            if self.scene in ('wrong-name', 'expired', 'untrusted'):
                return
            raise
        if self.scene in ('wrong-name', 'expired', 'untrusted'):
            raise AssertionError('sent a request to an unauthenticated server')
        if b'\r\n\r\n' not in self.request:
            return
        if self.sent or not re.fullmatch(
                rb'GET /v1/forecast\?latitude=-?\d{1,2}\.\d&longitude=-?\d{1,3}\.\d'
                rb'&current=temperature_2m,weather_code,cloud_cover&daily=sunrise,sunset'
                rb'&timeformat=unixtime&timezone=GMT&forecast_days=2 HTTP/1\.1\r\n'
                rb'Host: api\.open-meteo\.com\r\nAccept: application/json\r\nConnection: close\r\n\r\n',
                self.request):
            raise AssertionError('unexpected weather request')
        self.request = b''
        self.tls.write(response(self.scene))
        self.sent = True


class WeatherSim:
    weather_closed = True
    weather_error = 0
    weather_threads = threading.local()

    def find(self, dll, name):
        # The gateway shares the DLL, even while the two workers run together.
        if dll == 'ws2.dll' and (name == 'gethostbyname' or getattr(self.weather_threads, 'active', False)):
            return getattr(self, 'weather_' + name, None)
        return super().find(dll, name)

    def GetProcAddressW(self, mod, name, *_):
        if self.mods.get(mod) == 'ws2.dll' and self.wstr(name) == 'gethostbyname':
            self.weather_threads.active = True
        return super().GetProcAddressW(mod, name, *_)

    def weather_WSAStartup(self, version, out, *_):
        self.scene_weather = getattr(self.own, 'weather', None) or 'answer'
        if self.scene_weather not in SCENES:
            raise ValueError('unknown weather scene')
        self.wr(out, struct.pack('<HH', version, 0x202))
        return 0

    def weather_WSACleanup(self, *_):
        if not self.weather_closed:
            self.problem('weather socket left open')
        print('sim: weather closed', flush=True)
        return 0

    def weather_WSAGetLastError(self, *_):
        return self.weather_error

    def weather_gethostbyname(self, name, *_):
        self.weather_threads.active = True
        if self.cstr(name) != HOST.encode():
            self.problem('unexpected weather host')
        if self.scene_weather == 'names':
            self.weather_error = 11001
            return 0
        p = self.alloc(28)
        self.wr(p, struct.pack('<IIhhIII4s', name, 0, 2, 4, p + 16, p + 24, 0, b'\xc0\x00\x02\x01'))
        return p

    def weather_socket(self, family, kind, protocol, *_):
        if not self.weather_closed or (family, kind, protocol) != (2, 1, 6):
            self.problem('unexpected weather socket')
        self.weather_closed = self.weather_nonblocking = False
        return SOCKET

    def weather_ioctlsocket(self, sock, cmd, arg, *_):
        self.weather_nonblocking = (sock, cmd, self.r32(arg)) == (SOCKET, 0x8004667e, 1)
        return 0

    def weather_connect(self, sock, address, size, *_):
        if not self.weather_nonblocking or sock != SOCKET or size != 16 or self.rd(address, 8) != bytes.fromhex('0200 01bb c0000201'):
            self.problem('unexpected weather connection')
        self.weather_error = 10013 if self.scene_weather == 'blocked' else 10035
        self.weather_server = Server(Path(os.environ.get('WEATHER_CERTS', 'build/weather-test')), self.scene_weather)
        self.weather_waits = False
        return -1

    def weather_getsockopt(self, sock, level, option, out, size, *_):
        self.w32(out, 0)
        return 0

    def weather_select(self, _, read, write, error, timeout, *_args):
        seconds, micros = struct.unpack('<ii', self.rd(timeout, 8))
        if seconds or not 0 <= micros <= 40000:
            self.problem('weather select exceeded 40 ms')
        for p in (read, write, error):
            if p and (self.r32(p), self.r32(p + 4)) != (1, SOCKET):
                self.problem('unexpected weather socket set')
        if error:
            self.w32(error, 0)
        if write or self.weather_server.outgoing.pending or self.weather_server.sent or self.scene_weather == 'reset':
            return 1
        if not self.weather_waits:
            print('sim: weather waiting', flush=True)
            self.weather_waits = True
        self.w32(read, 0)
        self.rest(micros / 1000000)
        return 0

    def weather_send(self, sock, data, size, flags, *_):
        if sock != SOCKET or flags or self.weather_closed:
            self.problem('invalid weather send')
        n = min(size, 37)
        if self.scene_weather not in ('silent', 'end', 'reset'):
            self.weather_server.receive(bytes(self.rd(data, n)))
        return n

    def weather_recv(self, sock, out, size, flags, *_):
        if sock != SOCKET or flags or self.weather_closed:
            self.problem('invalid weather receive')
        if self.scene_weather == 'reset':
            self.weather_error = 10054
            return -1
        data = self.weather_server.outgoing.read(min(size, 53))
        self.wr(out, data)
        return len(data)

    def weather_closesocket(self, sock, *_):
        if sock != SOCKET or self.weather_closed:
            self.problem('invalid weather close')
        self.weather_closed = True
        self.weather_server = None
        return 0


if __name__ == '__main__':
    certificates(Path(sys.argv[1]))
