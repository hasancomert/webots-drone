"""Hakem testleri için Webots `controller` modülünün sahte (fake) sürümü.

Hakem script'i (resmi referee.py ya da referee_local.py) bu modülle çalıştırılınca
kafa konumları gerçek fizik yerine verilen bir yörünge fonksiyonundan gelir.
Böylece iki hakem Webots olmadan aynı girdiyle karşılaştırılabilir.
"""

import contextlib
import io
import os
import runpy
import sys
import types

TIME_STEP_MS = 10
MODE_PAUSE, MODE_REAL_TIME, MODE_FAST = 0, 1, 2


class FakeSim:
    """Sahte simülasyonun durumu.

    trajectory(index, t_ms) -> (x, y, z): index 0 = kırmızı (participant), 1 = mavi (opponent).
    stop_at_ms: bu zamandan sonra step() -1 döner (Webots kapanıyormuş gibi).
    """

    def __init__(self, trajectory, stop_at_ms=None):
        self.trajectory = trajectory
        self.stop_at_ms = stop_at_ms
        self.t_ms = 0
        self.modes = []
        self.quit_status = None
        self.quit_at_ms = None  # simulationQuit çağrıldığında simülasyon zamanı


def _make_module(sim):
    class _Motor:
        def setPosition(self, position):
            pass

    class _Head:
        def __init__(self, index):
            self.index = index

        def getPosition(self):
            return list(sim.trajectory(self.index, sim.t_ms))  # Webots gibi her çağrıda yeni liste

    class _Robot:
        def __init__(self, index):
            self.index = index

        def getFromProtoDef(self, name):
            assert name == 'HEAD_SLOT', name
            return _Head(self.index)

    class Supervisor:
        SIMULATION_MODE_PAUSE = MODE_PAUSE
        SIMULATION_MODE_REAL_TIME = MODE_REAL_TIME
        SIMULATION_MODE_FAST = MODE_FAST

        def getDevice(self, name):
            return _Motor()

        def getFromDef(self, name):
            return _Robot({'WRESTLER_RED': 0, 'WRESTLER_BLUE': 1}[name])

        def getBasicTimeStep(self):
            return float(TIME_STEP_MS)

        def getTime(self):
            return sim.t_ms / 1000

        def setLabel(self, *args):
            pass

        def step(self, duration_ms):
            if sim.stop_at_ms is not None and sim.t_ms >= sim.stop_at_ms:
                return -1
            sim.t_ms += duration_ms
            return 0

        def animationStopRecording(self):
            return False

        def simulationSetMode(self, mode):
            sim.modes.append(mode)

        def simulationQuit(self, status):
            sim.quit_status = status
            sim.quit_at_ms = sim.t_ms

    module = types.ModuleType('controller')
    module.Supervisor = Supervisor
    return module


def run_referee(script, sim, env=None):
    """Hakem script'ini sahte modülle çalıştırır, stdout'u döndürür."""
    saved_module = sys.modules.get('controller')
    saved_env = os.environ.copy()
    sys.modules['controller'] = _make_module(sim)
    os.environ.pop('CI', None)  # resmi hakemin CI dalı (3 sn uyku) testte çalışmasın
    os.environ.update(env or {})
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            runpy.run_path(str(script), run_name='__main__')
    finally:
        os.environ.clear()
        os.environ.update(saved_env)
        if saved_module is None:
            sys.modules.pop('controller', None)
        else:
            sys.modules['controller'] = saved_module
    return buffer.getvalue()
