# SPDX-License-Identifier: GPL-3.0-only
"""Put PermitSim before WeatherSim in CarSim: FreeLibrary comes from there. own.permit selects a scene.

Failure cases:
- Missing DLL, export, instance or listener memory. Never call a partial interface.
- A busy callback belongs to someone else. Ignore high bytes of C++ bools.
- Wrong object, order, priority, URL, lengths, stream kind or callback slot.
- Connection or start refused. Stop only a started stream, remove only our listener.
- First status wins, including synchronous, duplicate or contradictory callbacks.
- No status for two seconds, even across tick wrap. Late callbacks may outlive
  removal and must never affect a later registration.
- Repeated ask or end, partial setup, failed stop or removal, registration left open.
"""

SCENES = ('given', 'refused', 'connection', 'busy', 'no-object', 'missing', 'silent', 'late',
          'start', 'duplicate')
PERMIT_OBJECT = 0x7001
PERMIT_URLS = {b'https://api.open-meteo.com:443/': 'permit', b'https://raw.githubusercontent.com:443/': 'packs permit'}
PERMIT_OFF = '?SetOffEventCallback@QVICIFStreamCore@@QAA_NXZ'


class PermitSim:
    permit_module = None
    permit_step = 'idle'
    permit_listener = None
    permit_late = None
    permit_who = 'permit'                                    # as in PERMIT_URLS

    def GetProcAddressW(self, mod, name, *_):
        symbol = self.wstr(name)
        if self.mods.get(mod) == 'qtvictoriaif.dll' and '@QVICIFStreamCore@@' in symbol:
            self.permit_module = mod
            self.permit_scene = getattr(self.own, 'permit', None) or 'given'
            if self.permit_scene not in SCENES:
                raise ValueError(f'unknown permit scene {self.permit_scene!r}')
            if self.permit_scene == 'missing' and symbol == PERMIT_OFF:
                self.last_error = 127
                return 0
        return super().GetProcAddressW(mod, name, *_)

    def permit_check(self, this, step):
        if this != PERMIT_OBJECT or self.permit_step != step:
            self.problem(f'permit expected {self.permit_step}, got {step} on {this:#x}')

    def q_GetInstance_QVICIFStreamCore(self, *_):
        self.permit_check(PERMIT_OBJECT, 'idle')
        if self.permit_scene == 'missing':
            self.problem('permit used an incomplete interface')
        if self.permit_scene == 'no-object':
            return 0
        self.permit_step = 'on'
        return PERMIT_OBJECT

    def q_SetOnEventCallback_QVICIFStreamCore(self, this, callback, priority, *_):
        self.permit_check(this, 'on')
        if priority & 0xffff != 100 or not callback:
            self.problem('permit expected a listener with priority 100')
        if self.permit_scene == 'busy':
            self.permit_step = 'idle'
            return 0xab00
        table = self.r32(callback)
        if not table or not all(self.r32(table + 4 * i) for i in range(24)):
            self.problem('incomplete permit listener table')
        self.permit_listener = callback
        self.permit_step = 'connection'
        return 0xab01

    def q_RequestStreamConnection_QVICIFStreamCore(self, this, url, kind, stream, empty, *_):
        self.permit_check(this, 'connection')
        if kind & 0xffff != 1 or stream != 0:
            self.problem('wrong permit connection type')
        self.permit_who = url and PERMIT_URLS.get(bytes(self.rd(self.r32(url), min(self.r32(url + 4), 64))))
        if not self.permit_who:
            self.problem('wrong permit URL or length')
        if not empty or self.r32(empty + 4) or (self.r32(empty) and self.rd(self.r32(empty), 1) != b'\0'):
            self.problem('expected an empty second permit string')
        if self.permit_scene == 'connection':
            self.permit_step = 'off'
            return 7
        self.permit_step = 'start'
        return 1

    def permit_event(self, callback, status):
        return self.r32(self.r32(callback) + 8), callback, status, 0, 0

    def q_RequestStreamControl_QVICIFStreamCore(self, this, what, *_):
        if what == 1:
            self.permit_check(this, 'stop')
            self.permit_step = 'off'
            return 1
        self.permit_check(this, 'start')
        if what != 0:
            self.problem('wrong permit control')
        if self.permit_scene == 'start':
            self.permit_step = 'off'
            return 9
        self.permit_step = 'stop'
        if self.permit_scene not in ('silent', 'late'):
            status = 5 if self.permit_scene == 'refused' else 0
            self.todo.append(self.permit_event(self.permit_listener, status))
            if self.permit_scene == 'duplicate':
                self.todo.append(self.permit_event(self.permit_listener, 5))
        print(f'sim: {self.permit_who} started ({self.permit_scene})', flush=True)
        return 1

    def q_SetOffEventCallback_QVICIFStreamCore(self, this, *_):
        self.permit_check(this, 'off')
        if self.permit_scene == 'late':
            self.permit_late = self.permit_listener
        self.permit_listener = None
        self.permit_step = 'idle'
        print(f'sim: {self.permit_who} returned', flush=True)
        return 0xab01

    def FreeLibrary(self, mod, *_):
        result = super().FreeLibrary(mod, *_)
        if mod == self.permit_module:
            self.permit_module = None
            if self.permit_listener or self.permit_step != 'idle':
                self.problem('permit released its DLL before cleanup')
            if self.permit_late:
                # The event loop may already have stopped. Call back after SetOff returned.
                self.call_guest(*self.permit_event(self.permit_late, 5))
                self.permit_late = None
                print('sim: late permit event', flush=True)
        return result

    def run(self):
        rc = super().run()
        if self.permit_who == 'packs permit' and self.o.exit_after:
            return rc                                        # a pack may be under way at any moment, and the app has ended without a word
        if self.permit_listener or self.permit_step != 'idle' or self.permit_late:
            self.problem('permit registration or late event left at exit')
            return rc or 1
        return rc
