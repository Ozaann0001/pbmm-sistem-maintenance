"""Modul improvement yang terpasang. Kalau nanti ketiga sistem ingin digabung, salin folder modulnya ke sini."""

from importlib import import_module
from importlib.util import find_spec
from types import ModuleType

INSTALLED = [m for m in ("maintenance", "corrosion", "qhse") if find_spec(f"pbmm.{m}")]
RULES = {"maintenance": "rules", "corrosion": "service"}  # QHSE membuat alert langsung dari kamera


def load(module: str, name: str) -> ModuleType:
    return import_module(f"pbmm.{module}.{name}")
