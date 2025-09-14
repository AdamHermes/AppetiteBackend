import sys
import types

# Create a fake "pyaudioop" module to avoid ImportError
fake_audioop = types.ModuleType("pyaudioop")

# Stub out the functions pydub might try to use
def _not_implemented(*args, **kwargs):
    raise NotImplementedError("audioop was removed in Python 3.13")

fake_audioop.avg = _not_implemented
fake_audioop.rms = _not_implemented
fake_audioop.maxpp = _not_implemented
fake_audioop.findmax = _not_implemented
fake_audioop.tomono = _not_implemented
fake_audioop.add = _not_implemented
fake_audioop.mul = _not_implemented

sys.modules["pyaudioop"] = fake_audioop
