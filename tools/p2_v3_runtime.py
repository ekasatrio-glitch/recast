"""Isolated adapter for the frozen v2 L4 runtime and 36 shared extraction requests."""
from hashlib import sha256
from pathlib import Path
from types import ModuleType, SimpleNamespace

from tools.p2_l4_delivery import START

COUNTS = {"recast-default": 156, "recast-sealion27": 36}
LAYERS = {"recast-default": ["33", "33"], "recast-sealion27": ["63", "63"]}
_WORKER = Path(__file__).with_name("p2_v2_worker.py")
_DELIVERY = Path(__file__).with_name("p2_v2_delivery.py")
_WORKER_SHA = "dabaf016e481ae24d13d3e55359734ac5ab860c7bb9e9de4e11f0f2efd2d1d67"
_DELIVERY_SHA = "54ade474484ef35c172d364936f0a53fc99a64ffae71ba1f1f698241a59bfe83"


def _locked(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("Sidik sumber v2 berubah " + path.name)
    return data


def worker_bytes():
    # A shared input must have exactly the same prompt, schema and sampling
    # options. Each alias retains its own response and checkpoint namespace.
    source = _locked(_WORKER, _WORKER_SHA)
    changes = (
        (b"180 independent", b"192 independent"),
        (b'COUNTS = {"recast-default": 120, "recast-sealion27": 60}',
         b'COUNTS = {"recast-default": 156, "recast-sealion27": 36}'),
        (b"    seen = set()\n    for alias, requests in batches.items():", b'''    small, large = vm.ALIASES
    for key, request in batches[large].items():
        if key not in batches[small] or dict(request, model=small) != batches[small][key]:
            raise ValueError("Shared request differs between models.")
    for alias, requests in batches.items():
        seen = set()'''),
    )
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError("Struktur pekerja v2 berbeda.")
        source = source.replace(old, new)
    compile(source, "p2_l4_capture.py", "exec")
    return source


def _isolated(path, source):
    # Private namespaces prevent the adapter from modifying imported v2 modules.
    mod = ModuleType("_cross_" + path.stem)
    mod.__file__ = str(path)
    exec(compile(source, path, "exec"), mod.__dict__)
    return mod


def read_inputs(stub_vm):
    worker = _isolated(_WORKER, worker_bytes())
    if worker.COUNTS != COUNTS or worker.LAYERS != LAYERS:
        raise ValueError("Konfigurasi GPU atau rute berbeda.")
    return worker.read_inputs(stub_vm)


def _transport():
    module = _isolated(_DELIVERY, _locked(_DELIVERY, _DELIVERY_SHA))
    module.COUNTS = COUNTS.copy()
    module.WORKER = SimpleNamespace(read_bytes=worker_bytes)
    return module


def payload(folder):
    return _transport().payload(folder)


def run(folder, revision):
    return _transport().run(folder, revision)


def resume(folder):
    return _transport().resume(folder)
