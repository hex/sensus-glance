# SPDX-License-Identifier: GPL-3.0-only
"""Put FirewallSim before PermitSim. own.firewall selects a scene.

Failure cases:
- Without a scene every call is a problem. Never try before a weather denial.
- Missing library or export. No path, truncated path, foreign program, absent or empty blob.
- Refused session, non-dynamic session, wrong key or weight, occupied sublayer.
- Wrong layer, action, flags, weight, app, protocol or remote port. Missing, duplicate
  or extra conditions. Failure of either filter must close the entire session.
- A successful rule may still leave the connection blocked. No wider retry.
- Out-of-order calls, duplicate opening, premature free, double or missing release,
  failed close, partial setup and resources left when the program ends.
"""

import struct
from uuid import UUID

SCENES = ('open', 'blocked', 'missing', 'no-name', 'session', 'exists', 'second', 'no-id', 'first')
FIREWALL_DLL = 'fwpuclnt.dll'
FIREWALL_ENGINE = 0x7301
FIREWALL_KEY = UUID('5ef07ae5-2a88-4bd5-9324-673c6318449a').bytes_le
FIREWALL_LAYER = UUID('c38d57d1-05a7-4c33-904f-7fbceee60e82').bytes_le
FIREWALL_PROTOCOL = UUID('3971ef2b-623e-4f9a-8cb1-6e79b806b9a7').bytes_le
FIREWALL_PORT = UUID('c35a604d-d22b-4e1a-91b4-68f674ee674b').bytes_le
FIREWALL_APP = UUID('d78e1e87-8644-4ea5-9437-d809ecefc971').bytes_le
FIREWALL_FUNCTIONS = {'FwpmGetAppIdFromFileName0', 'FwpmFreeMemory0', 'FwpmEngineOpen0',
                      'FwpmSubLayerAdd0', 'FwpmFilterAdd0', 'FwpmEngineClose0'}
FIREWALL_PAIRS = ((6, 443), (17, 53))


class FirewallSim:
    firewall_module = None
    firewall_step = 'idle'
    firewall_engine = False
    firewall_blob = 0
    firewall_count = 0

    def firewall_scene(self):
        return getattr(self.own, 'firewall', None)

    def firewall_lets(self, protocol, port):
        return (self.firewall_scene() == 'open' and self.firewall_engine and self.firewall_count == 2
                and (protocol, port) in FIREWALL_PAIRS)

    def firewall_check(self, step, engine=FIREWALL_ENGINE):
        if self.firewall_step != step or engine != FIREWALL_ENGINE:
            self.problem(f'firewall expected {self.firewall_step}, got {step} on {engine:#x}')
            return False
        return True

    def find(self, dll, name):
        # Without a scene the calls below must still be seen.
        if dll == FIREWALL_DLL and self.firewall_scene():
            return getattr(self, 'firewall_' + name, None)
        return super().find(dll, name)

    def n_FwpmEngineOpen0(self, *_):
        self.problem('the app changes the firewall without a scene')
        return 5

    n_FwpmSubLayerAdd0 = n_FwpmFilterAdd0 = n_FwpmEngineClose0 = n_FwpmEngineOpen0

    def LoadLibraryW(self, name, *_):
        mod = super().LoadLibraryW(name, *_)
        if mod and self.mods.get(mod) == FIREWALL_DLL and self.firewall_scene():
            if self.firewall_scene() not in SCENES:
                raise ValueError(f'unknown firewall scene {self.firewall_scene()!r}')
            if not getattr(self, 'weather_refused', False):
                self.problem('firewall before a weather refusal')
            self.firewall_check('idle')
            self.firewall_module = mod
            self.firewall_exports = set()
            self.firewall_step = 'exports'
        return mod

    def GetProcAddressW(self, mod, name, *_):
        if mod == self.firewall_module:
            self.firewall_check('exports')
            symbol = self.wstr(name)
            if self.firewall_scene() == 'missing' and symbol == 'FwpmEngineClose0':
                self.firewall_step = 'unload'
                self.last_error = 127
                return 0
            self.firewall_exports.add(symbol)
            if self.firewall_exports == FIREWALL_FUNCTIONS:
                self.firewall_step = 'path'
        return super().GetProcAddressW(mod, name, *_)

    def GetModuleFileNameW(self, mod, out, n, *_):
        if not self.firewall_module or self.firewall_step == 'active':
            return super().GetModuleFileNameW(mod, out, n, *_)
        self.firewall_check('path')
        if mod:
            self.problem('firewall asked for another program')
        if self.firewall_scene() == 'no-name':
            self.firewall_step = 'unload'
            self.last_error = 2
            return 0
        size = super().GetModuleFileNameW(mod, out, n, *_)
        self.firewall_path = self.wstr(out)
        self.firewall_step = 'identify'
        return size

    def firewall_FwpmGetAppIdFromFileName0(self, path, out, *_):
        if not self.firewall_check('identify'):
            return 5
        if not self.firewall_path or self.wstr(path) != self.firewall_path:
            self.problem('firewall got the wrong executable')
            return 5
        if self.firewall_scene() == 'no-id':
            self.firewall_step = 'unload'
            return 2
        p = self.alloc(12)
        self.firewall_identity = struct.pack('<II4s', 4, p + 8, b'app\0')
        self.wr(p, self.firewall_identity)
        self.w32(out, p)
        self.firewall_blob = p
        self.firewall_step = 'session'
        return 0

    def firewall_FwpmEngineOpen0(self, server, authn, identity, session, out, *_):
        if not self.firewall_check('session'):
            return 5
        self.firewall_step = 'free'
        if ((server, authn, identity) != (0, 10, 0) or not session or
                self.rd(session, 48) != bytes(24) + b'\x01' + bytes(23)):
            self.problem('expected a local dynamic firewall session')
            return 5
        if self.firewall_scene() == 'session':
            return 5
        self.w32(out, FIREWALL_ENGINE)
        self.firewall_engine = True
        self.firewall_step = 'sublayer'
        return 0

    def firewall_FwpmSubLayerAdd0(self, engine, layer, security, *_):
        if not self.firewall_check('sublayer', engine):
            return 5
        self.firewall_step = 'free'
        if (security or self.rd(layer, 16) != FIREWALL_KEY or self.rd(layer + 15, 1) != b'\x9a'
                or self.rd(layer + 24, 18) != bytes(16) + b'\xff\xff'):
            self.problem('wrong firewall sublayer, package or weight')
            return 5
        if self.firewall_scene() == 'exists':
            return 0x80320009
        self.firewall_step = 'filter'
        return 0

    def firewall_valid(self, f, pair):
        weight, conditions = self.r32(f + 76), self.r32(f + 84)
        if (self.rd(f, 16) != bytes(16) or self.rd(f + 24, 16) != b'\x08' + bytes(15)
                or self.rd(f + 40, 32) != FIREWALL_LAYER + FIREWALL_KEY
                or self.r32(f + 72) != 4 or not weight or self.rd(weight, 8) != b'\xff' * 8
                or self.r32(f + 80) != 3 or not conditions or self.r32(f + 88) != 0x1002
                or self.rd(f + 92, 60) != bytes(60)):
            return False
        expected = {FIREWALL_PROTOCOL: (1, pair[0]), FIREWALL_PORT: (2, pair[1]),
                    FIREWALL_APP: (12, self.firewall_blob)}
        for i in range(3):
            key, match, kind, value = struct.unpack('<16sIII', self.rd(conditions + i * 28, 28))
            if match != 0 or expected.pop(key, None) != (kind, value):
                return False
        return self.rd(self.firewall_blob, 12) == self.firewall_identity

    def firewall_FwpmFilterAdd0(self, engine, f, security, out, *_):
        if not self.firewall_check('filter', engine) or self.firewall_count >= 2:
            return 5
        self.firewall_step = 'free'
        if security or not self.firewall_valid(f, FIREWALL_PAIRS[self.firewall_count]):
            self.problem('wrong weather filter or conditions')
            return 5
        if self.firewall_scene() == ('first', 'second')[self.firewall_count]:
            return 5
        self.firewall_count += 1
        if out:
            self.wr(out, struct.pack('<Q', self.firewall_count))
        if self.firewall_count == 1:
            self.firewall_step = 'filter'
        else:
            print('sim: weather firewall open', flush=True)
        return 0

    def firewall_FwpmFreeMemory0(self, pp, *_):
        if not self.firewall_check('free') or not self.firewall_blob or self.r32(pp) != self.firewall_blob:
            self.problem('wrong or repeated firewall free')
            return
        self.w32(pp, 0)
        self.firewall_blob = 0
        self.firewall_step = 'active' if self.firewall_engine else 'unload'

    def firewall_FwpmEngineClose0(self, engine, *_):
        if not self.firewall_check('active', engine):
            return 5
        self.firewall_engine = False
        self.firewall_count = 0
        self.firewall_step = 'unload'
        print('sim: weather firewall closed', flush=True)
        return 0

    def FreeLibrary(self, mod, *_):
        if mod == self.firewall_module:
            self.firewall_check('unload')
            self.firewall_module = None
            self.firewall_step = 'idle'
        return super().FreeLibrary(mod, *_)

    def run(self):
        rc = super().run()
        if self.firewall_module or self.firewall_engine or self.firewall_blob or self.firewall_step != 'idle':
            self.problem('firewall session, app id or library left open')
            return rc or 1
        return rc
