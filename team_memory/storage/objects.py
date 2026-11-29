"""Canonical storage entry point; the original file is a frozen hash anchor.

Historical dataset manifests bind team_memory/store.py byte-for-byte. Import
that one implementation instead of duplicating it or changing those manifests.
"""
from importlib import import_module as _import_module
import sys as _sys

_sys.modules[__name__] = _import_module("team_memory.store")
# Windows only: Store.put must close its temp file before unlinking it (no-op on POSIX).
_import_module("team_memory.storage.portable").patch_store(_sys.modules[__name__])
