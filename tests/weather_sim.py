# SPDX-License-Identifier: GPL-3.0-only
"""Put WeatherSim before TileSim in CarSim's bases. self.own.weather selects a scene, self.utc() is the unit's time.
Open-Meteo is played by Python's ssl in memory, without a socket. The program is the one that goes into the package, with its two roots: load() puts
the name and the key of tests/certs/trusted.pem in the place of the second one, in the simulated memory only.
For 'end', stop the app after the 'weather waiting' line.
For 'stops' it also puts QUIET_MS among the weather's limits, which have none for the time without a byte.
The unit refuses with error 10013 in four places: 'blocked' the connection at once, 'blocked-late' the same connection a moment later, 'blocked-name' the lookup, and
'blocked-send' the first bytes on a connection that stands. A rule of the firewall helps against the first three.
'slow-name' answers like 'answer', after a lookup of SLOW_NAME seconds: time in which the page can be hidden before the request has gone out.

raw.githubusercontent.com is played the same way: self.own.packs has a scene of PACK_SCENES for each request, of which the last goes on, and
self.own.pack_files the folder with the packs. One program asks one server at a time, so both share what is called weather_ here.
What can go wrong with a pack:
- Another request than the one that is allowed, something about the app or the car in it, or one for a file that the server does not have.
- A head that ends in the middle of a call of take, or in the middle of its last line.
- Another status, with the right bytes behind it. A redirect that is followed.
- One byte wrong, one too many, one too few, and a server that says so itself in Content-Length, for which the length of the list counts.
- A head without end: 'head' has one of 9 KB.
- An answer that stops in the middle, with the connection open: 'stops' puts QUIET_MS in the place of the 30 s, 'half' leaves them.
- A pack that takes long, while the weather is due: 'slow' and 'slower' answer after the seconds in SLOW.
- The mark that stands for the whole of a pack, or goes before an answer has begun.
"""
from pathlib import Path
import re
import ssl
import struct

PACK_SCENES = ('answer', 'names', 'blocked', '404', '302', 'wrong', 'long', 'short', 'head', 'slow', 'slower', 'stops', 'half')
SCENES = ('answer', 'names', 'slow-name', 'blocked', 'blocked-late', 'blocked-name', 'blocked-send', 'reset', 'wrong-name', 'expired', 'untrusted',
          '429', '500', 'chunked', 'short', 'large', 'silent', 'stops', 'end')
LIMITS, QUIET_MS = (10000, 15000), 3000                      # connect_ms and whole_ms in host/weather.c, and what quiet_ms gets
PACK_LIMITS = 10000, 900000, 30000                           # and all three in host/fetch.c
SLOW = {'slow': 5, 'slower': 16}
SLOW_NAME = 6                                                # seconds that the lookup of 'slow-name' takes, less than connect_ms
SOCKET = 0x7201
HOST, PACKS = 'api.open-meteo.com', 'raw.githubusercontent.com'
ADDRESSES = {HOST: b'\xc0\x00\x02\x01', PACKS: b'\xc0\x00\x02\x02'}
HERE = Path(__file__).resolve().parent
CERTS = HERE / 'certs'


def root_bytes(name):
    """an array of host/weather_roots.h"""
    text = (HERE.parent / 'host/weather_roots.h').read_text()
    return bytes(int(b, 16) for b in re.findall(r'0x(..)', re.search(rf'{name}\[\] = {{(.*?)}}', text, re.S)[1]))


def test_root():
    """the subject and the P-384 point of trusted.pem, which is its own issuer: the point is what follows the head of an uncompressed one"""
    der = ssl.PEM_cert_to_DER_cert((CERTS / 'trusted.pem').read_text())
    name = der[der.index(bytes.fromhex('304f310b')):][:81]
    head = bytes.fromhex('03620004')
    return name, der[der.index(head) + 3:][:97]


def response(scene, now):
    """snow at -2.6 degrees, and the sun goes down in ten minutes"""
    body = (b'{"current":{"time":%d,"temperature_2m":-2.6,"weather_code":75,"cloud_cover":100},"daily":{"sunrise":[%d,%d],"sunset":[%d,%d]}}'
            % (now - now % 900, now - 28800, now + 57600, now + 600, now + 87000))
    if scene in ('429', '500'):
        return f'HTTP/1.1 {scene} Error\r\nContent-Length: 0\r\n\r\n'.encode()
    if scene == 'chunked':
        return (b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n' +
                b''.join(b'1\r\n%c\r\n' % c for c in body) + b'0\r\n\r\n')
    if scene == 'large': body = body.ljust(9216)
    head = b'HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n' % len(body)
    return head + (body[:-1] if scene in ('short', 'stops') else body)


def weather_answers(scene, place, now):
    """place: where the car is, in degrees -> what turns a request into the pieces of its answer, each a TLS record or more"""
    def answers(request):
        asked = re.fullmatch(
                rb'GET /v1/forecast\?latitude=(-?\d{1,2}\.\d)&longitude=(-?\d{1,3}\.\d)'
                rb'&current=temperature_2m,weather_code,cloud_cover&daily=sunrise,sunset'
                rb'&timeformat=unixtime&timezone=GMT&forecast_days=2 HTTP/1\.1\r\n'
                rb'Host: api\.open-meteo\.com\r\nAccept: application/json\r\nConnection: close\r\n\r\n',
                request)
        if not asked:
            raise AssertionError('unexpected weather request')
        if any(abs(float(a) - b) > 0.07 for a, b in zip(asked.groups(), place)):      # half a tenth, and what the car has driven
            raise AssertionError('the weather of another place is asked for')
        print('sim: the weather is asked for', flush=True)
        return [response(scene, now)]
    return answers


def pack_answers(scene, folder, n):
    """the same for a pack out of this folder. n: which request of the run it is, so that the head ends at another place in each"""
    def answers(request):
        asked = re.fullmatch(rb'GET /hex/sensus-glance-pictures/main/([0-9a-f]{16})\.pack HTTP/1\.1\r\nHost: raw\.githubusercontent\.com\r\n'
                             rb'Accept-Encoding: identity\r\nConnection: close\r\n\r\n', request)
        if not asked:
            raise AssertionError(f'unexpected request for a pack: {request!r}')
        name = asked[1].decode()
        print(f'sim: a pack is asked for: {name}', flush=True)
        pack = (Path(folder) / f'{name}.pack').read_bytes()
        body = {'wrong': pack[:-1] + bytes([pack[-1] ^ 1]), 'long': pack + b'.', 'short': pack[:-1]}.get(scene, pack)
        status = {'404': '404 Not Found', '302': '302 Found\r\nLocation: https://elsewhere.invalid/'}.get(scene, '200 OK')
        head = (f'HTTP/1.1 {status}\r\nConnection: close\r\nContent-Length: {len(body)}\r\nCache-Control: max-age=300\r\n'
                "Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; sandbox\r\nContent-Type: application/octet-stream\r\n"
                f'ETag: "{name * 4}"\r\nX-Served-By: {"cache-test, " * (750 if scene == "head" else 60)}\r\n\r\n').encode()
        if scene in ('stops', 'half'): body = body[:len(body) // 2]
        first, last = (7, 12, 13)[n % 3], len(head) - n % 4
        return [head[:first], head[first:last], head[last:] + body]
    return answers


class Server:
    def __init__(self, scene, host, cert, answers):
        self.scene, self.host, self.answers = scene, host, answers
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(CERTS / (cert + '.pem'), CERTS / (cert + '.key'))
        context.sni_callback = self.sni
        self.incoming, self.outgoing = ssl.MemoryBIO(), ssl.MemoryBIO()
        self.tls = context.wrap_bio(self.incoming, self.outgoing, server_side=True)
        self.request = b''
        self.sent = False

    def sni(self, connection, name, context):
        if name != self.host:
            return ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME
        return None

    def receive(self, data):
        self.incoming.write(data)
        try:
            self.tls.do_handshake()
            self.request += self.tls.read()
        except ssl.SSLWantReadError:
            return
        except ssl.SSLZeroReturnError:                           # the app closes in good order too, after the answer
            if not self.sent: raise
            return
        except ssl.SSLError:
            if self.scene in ('wrong-name', 'expired', 'untrusted'):
                return
            raise
        if self.scene in ('wrong-name', 'expired', 'untrusted'):
            raise AssertionError('sent a request to an unauthenticated server')
        if b'\r\n\r\n' not in self.request:
            return
        if self.sent:
            raise AssertionError('a second request')
        for piece in self.answers(self.request):
            while piece:
                piece = piece[self.tls.write(piece):]            # one TLS record
        self.request = b''
        self.sent = True
        if self.host == PACKS and self.scene not in ('stops', 'half'):
            try: self.tls.unwrap()                               # the end in good order
            except ssl.SSLWantReadError: pass


class WeatherSim:
    weather_closed = True
    weather_error = 0
    weather_lookups = pack_lookups = 0
    weather_refused = False
    weather_who = 'weather'                                      # or 'packs': who has the network

    def load(self, d):
        for real, test in zip((root_bytes('dn2'), root_bytes('point')), test_root()):
            if d.count(real) != 1 or len(real) != len(test):
                raise ValueError(f'the second root is {d.count(real)} times in the program')
            d = d.replace(real, test)
        if self.own.weather == 'stops':
            limits = struct.pack('<3I', *LIMITS, 0)
            if d.count(limits) != 1:
                raise ValueError(f"the weather's limits are {d.count(limits)} times in the program")
            d = d.replace(limits, struct.pack('<3I', *LIMITS, QUIET_MS))
        if 'stops' in self.own.packs:
            limits = struct.pack('<3I', *PACK_LIMITS)
            if d.count(limits) != 1:
                raise ValueError(f"the packs' limits are {d.count(limits)} times in the program")
            d = d.replace(limits, struct.pack('<3I', *PACK_LIMITS[:2], QUIET_MS))
        super().load(d)

    def find(self, dll, name):
        return getattr(self, 'weather_' + name, None) if dll == 'ws2.dll' else super().find(dll, name)

    def WaitForSingleObject(self, handle, ms, *_):
        thread = self.handles.get(handle)
        if not hasattr(thread, 'is_alive'):
            self.last_error = 6
            return -1
        # The guest thread needs the simulator lock before it can return.
        end = self.now() + ms / 1000
        while thread.is_alive():
            remaining = end - self.now()
            if remaining <= 0:
                return 258
            self.rest(min(remaining, 0.005))
        return 0

    def FreeLibrary(self, mod, *_):
        if not self.mods.get(mod):
            self.last_error = 6
            return 0
        self.mods[mod] = None  # LoadLibraryW numbers modules by the size of this table.
        return 1

    def weather_WSAStartup(self, version, out, *_):
        self.scene_weather = getattr(self.own, 'weather', None) or 'answer'
        if self.scene_weather not in SCENES:
            raise ValueError('unknown weather scene')
        self.wr(out, struct.pack('<HH', version, 0x202))
        return 0

    def weather_WSACleanup(self, *_):
        if not self.weather_closed:
            self.problem('weather socket left open')
        print(f'sim: {self.weather_who} closed', flush=True)
        return 0

    def weather_WSAGetLastError(self, *_):
        return self.weather_error

    def weather_gethostbyname(self, name, *_):
        self.weather_host = self.cstr(name).decode()
        if self.weather_host == PACKS:
            self.weather_who = 'packs'
            self.scene_weather = self.own.packs[min(self.pack_lookups, len(self.own.packs) - 1)]
            self.pack_lookups += 1
            print(f'sim: packs lookup {self.pack_lookups}', flush=True)
        else:
            if self.weather_host != HOST:
                self.problem('unexpected weather host')
            self.weather_who = 'weather'
            self.weather_lookups += 1
            print(f'sim: weather lookup {self.weather_lookups}', flush=True)
        if self.scene_weather == 'names':
            self.weather_error = 11001
            return 0
        if self.scene_weather == 'blocked-name' and not self.weather_let(17, 53):
            return 0
        if self.scene_weather == 'slow-name':
            end = self.now() + SLOW_NAME
            while self.now() < end: self.rest(0.01)
        p = self.alloc(28)
        self.wr(p, struct.pack('<IIhhIII4s', name, 0, 2, 4, p + 16, p + 24, 0, ADDRESSES[self.weather_host]))
        return p

    def weather_let(self, protocol, port):
        """the unit lets this out. If not, error 10013 says so, and only from then on a rule of the firewall may come"""
        lets = getattr(self, 'firewall_lets', None)
        if lets and lets(protocol, port):
            self.scene_weather = 'answer'
            return True
        self.weather_refused = True
        self.weather_error = 10013
        return False

    def weather_socket(self, family, kind, protocol, *_):
        if not self.weather_closed or (family, kind, protocol) != (2, 1, 6):
            self.problem('unexpected weather socket')
        self.weather_closed = self.weather_nonblocking = False
        return SOCKET

    def weather_ioctlsocket(self, sock, cmd, arg, *_):
        self.weather_nonblocking = (sock, cmd, self.r32(arg)) == (SOCKET, 0x8004667e, 1)
        return 0

    def weather_connect(self, sock, address, size, *_):
        if not self.weather_nonblocking or sock != SOCKET or size != 16 or self.rd(address, 8) != bytes.fromhex('0200 01bb') + ADDRESSES[self.weather_host]:
            self.problem('unexpected weather connection')
        if self.scene_weather == 'blocked' and not self.weather_let(6, 443):
            return -1
        self.weather_late = self.scene_weather == 'blocked-late' and not self.weather_let(6, 443)
        self.weather_error = 10035
        scene = self.scene_weather
        if self.weather_who == 'packs':
            self.weather_server = Server(scene, PACKS, 'pictures', pack_answers(scene, self.own.pack_files, self.pack_lookups))
        else:
            cert = scene if scene in ('wrong-name', 'expired', 'untrusted') else 'answer'
            self.weather_server = Server(scene, HOST, cert, weather_answers(scene, self.own.drive[:2], int(self.utc())))
        self.weather_waits = False
        self.slow_until = self.now() + SLOW.get(self.scene_weather, 0)
        return -1

    def weather_getsockopt(self, sock, level, option, out, size, *_):
        self.w32(out, 10013 if self.weather_late else 0)
        return 0

    def weather_select(self, _, read, write, error, timeout, *_args):
        seconds, micros = struct.unpack('<ii', self.rd(timeout, 8))
        if seconds or not 0 <= micros <= 40000:
            self.problem('weather select exceeded 40 ms')
        for p in (read, write, error):
            if p and (self.r32(p), self.r32(p + 4)) != (1, SOCKET):
                self.problem('unexpected weather socket set')
        if error and self.weather_late:                          # the connection has failed, and SO_ERROR says why
            self.w32(write, 0)
            return 1
        if error:
            self.w32(error, 0)
        closed = self.weather_server.sent and self.scene_weather not in ('stops', 'half')
        slow = self.weather_server.sent and self.now() < self.slow_until
        if write or not slow and (self.weather_server.outgoing.pending or closed or self.scene_weather == 'reset'):
            return 1
        if not self.weather_waits:
            print(f'sim: {self.weather_who} waiting', flush=True)
            self.weather_waits = True
        self.w32(read, 0)
        self.rest(micros / 1000000)
        return 0

    def weather_send(self, sock, data, size, flags, *_):
        if sock != SOCKET or flags or self.weather_closed:
            self.problem('invalid weather send')
        if self.scene_weather == 'blocked-send':
            self.weather_error = 10013
            return -1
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
        data = self.weather_server.outgoing.read(min(size, 1400 if self.weather_who == 'packs' else 53))
        self.wr(out, data)
        return len(data)

    def weather_closesocket(self, sock, *_):
        if sock != SOCKET or self.weather_closed:
            self.problem('invalid weather close')
        self.weather_closed = True
        self.weather_server = None
        return 0
