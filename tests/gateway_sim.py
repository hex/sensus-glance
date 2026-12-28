# SPDX-License-Identifier: GPL-3.0-only
"""Put GatewaySim before TileSim in CarSim's bases. self.own.gateway selects a scene.
The only traffic is bytes in the ARM program's memory."""
import struct

SCENES = ('answer', 'closed', 'blocked', 'silent', 'split', 'length', 'denied', 'refused', 'pending', 'alive',
          'unreachable', 'timeout', 'nack', 'limit', 'wrong-source')
ACTIVATE = bytes.fromhex('02 fd 00 05 00000007 0e80 00 00000000')
PRESSURE = bytes.fromhex('02 fd 80 01 00000007 0e80 1630 22 f4 0b')
ALIVE = bytes.fromhex('02 fd 00 08 00000002 0e80')
ACCEPT = bytes.fromhex('02 fd 00 06 00000009 0e80 1000 10 00000000')
ACK = bytes.fromhex('02 fd 80 02 00000005 1630 0e80 00')
ANSWER = bytes.fromhex('02 fd 80 01 00000008 1630 0e80 62 f4 0b 65')
SOCKET = 0x7101


class GatewaySim:
    gateway_sent = b''
    gateway_closed = True
    gateway_connections = 0
    gateway_error = 0
    gateway_startups = 0
    firewall_attempted = False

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

    def n_FwpmEngineOpen0(self, *_):
        self.firewall_attempted = True
        self.problem('gateway tried to change firewall policy')
        return 5

    n_FwpmSubLayerAdd0 = n_FwpmFilterAdd0 = n_FwpmEngineClose0 = n_FwpmEngineOpen0

    def n_WSAStartup(self, version, out, *_):
        self.scene_gateway = getattr(self.own, 'gateway', 'answer')
        if self.scene_gateway not in SCENES:
            raise ValueError(f'unknown gateway scene {self.scene_gateway!r}')
        self.gateway_startups += 1
        self.wr(out, struct.pack('<HH', version, 0x202))
        return 0

    def n_WSACleanup(self, *_):
        self.gateway_startups -= 1
        if not self.gateway_closed or self.gateway_startups:
            self.problem('gateway left a socket open or unbalanced WSAStartup')
        print(f'sim: gateway closed={self.gateway_closed} firewall_attempted={self.firewall_attempted}', flush=True)
        return 0

    def n_WSAGetLastError(self, *_): return self.gateway_error

    def n_socket(self, family, kind, protocol, *_):
        if (family, kind) != (2, 1) or protocol not in (0, 6) or not self.gateway_closed:
            self.problem('expected one IPv4 TCP socket')
            return -1
        self.gateway_closed = self.nonblocking = self.eof = False
        self.incoming, self.outgoing, self.expected = b'', b'', ACTIVATE
        return SOCKET

    def n_closesocket(self, sock, *_):
        if sock != SOCKET or self.gateway_closed:
            self.problem('gateway closed an invalid socket')
        self.gateway_closed = True
        return 0

    def n_ioctlsocket(self, sock, cmd, arg, *_):
        self.nonblocking = (sock, cmd, self.r32(arg)) == (SOCKET, 0x8004667e, 1)
        if not self.nonblocking:
            self.problem('expected FIONBIO')
            return -1
        return 0

    def n_connect(self, sock, address, size, *_):
        self.gateway_connections += 1
        if not self.nonblocking or sock != SOCKET or size != 16 or self.rd(address, 8) != bytes.fromhex('0200 3458 c6122001'):
            self.problem('unexpected gateway connection')
        self.gateway_error = 10013 if self.scene_gateway == 'blocked' else 10035
        return -1

    def n_select(self, _, read, write, error, timeout, *_args):
        seconds, micros = struct.unpack('<ii', self.rd(timeout, 8))
        delay = seconds + micros / 1000000
        if not 0 <= delay <= 0.05:
            self.problem(f'gateway waited {delay} s in select')
            return -1
        ready = 0
        refused = self.scene_gateway == 'unreachable'
        writable = not refused and self.scene_gateway != 'timeout'
        for address, available in ((read, self.incoming or self.eof), (write, writable), (error, refused)):
            if not address:
                continue
            if (self.r32(address), self.r32(address + 4)) != (1, SOCKET):
                self.problem('unexpected gateway socket set')
            if available:
                ready += 1
            else:
                self.w32(address, 0)
        if not ready:
            self.rest(delay)
        return ready

    def n_getsockopt(self, sock, level, option, out, size, *_):
        if (sock, level, option, self.r32(size)) != (SOCKET, 0xffff, 0x1007, 4):
            self.problem('expected SO_ERROR')
        self.w32(out, 10061 if self.scene_gateway == 'unreachable' else 0)
        return 0

    def n_send(self, sock, data, size, flags, *_):
        if sock != SOCKET or flags or self.gateway_closed:
            self.problem('invalid gateway send')
        n = min(size, 5) if self.scene_gateway == 'split' else size
        chunk = bytes(self.rd(data, n))
        self.gateway_sent += chunk
        self.outgoing += chunk
        print(f'sim: gateway sent {chunk.hex()}', flush=True)
        if not self.expected.startswith(self.outgoing):
            self.problem(f'unexpected gateway message {self.outgoing.hex()}')
            self.gateway_error = 10054
            return -1
        if self.expected == self.outgoing:
            self.respond(self.outgoing)
            self.outgoing = b''
        return n

    def respond(self, message):
        scene = self.scene_gateway
        self.expected = b''
        if message == ACTIVATE:
            if scene == 'closed':
                self.eof = True
            elif scene == 'length':
                self.incoming = bytes.fromhex('02 fd 00 06 ffffffff')
            elif scene == 'denied':
                self.incoming = bytes.fromhex('02 fd 00 06 00000009 0e80 1000 02 00000000')
            else:
                self.expected, self.incoming = PRESSURE, ACCEPT
        elif message == ALIVE:
            self.incoming = ANSWER
        elif scene == 'alive':
            self.expected, self.incoming = ALIVE, ACK + bytes.fromhex('02 fd 00 07 00000000')
        elif scene == 'refused':
            self.incoming = ACK + bytes.fromhex('02 fd 80 01 00000007 1630 0e80 7f 22 31')
        elif scene in ('pending', 'limit'):
            pending = bytes.fromhex('02 fd 80 01 00000007 1630 0e80 7f 22 78')
            self.incoming = ACK + pending * (4 if scene == 'limit' else 1) + ANSWER
        elif scene == 'nack':
            self.incoming = bytes.fromhex('02 fd 80 03 00000005 1630 0e80 03')
        elif scene == 'wrong-source':
            self.incoming = bytes.fromhex('02 fd 80 01 00000008 1631 0e80 62 f4 0b 65')
        else:
            self.incoming = ACK if scene == 'silent' else ACK + ANSWER

    def n_recv(self, sock, out, size, flags, *_):
        if sock != SOCKET or flags or self.gateway_closed:
            self.problem('invalid gateway recv')
        if not self.incoming:
            if self.eof:
                return 0
            self.gateway_error = 10035
            return -1
        n = min(size, 4) if self.scene_gateway == 'split' else size
        chunk, self.incoming = self.incoming[:n], self.incoming[n:]
        self.wr(out, chunk)
        return len(chunk)
