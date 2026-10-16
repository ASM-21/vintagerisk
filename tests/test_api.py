"""Guards on the public surface.

Two bugs in this repo came from package-level exports shadowing same-named
submodules: `from vintagerisk import validate` returned the property-schema
function instead of the track-1 module, and later the same thing happened to
`coverage`. Both failed at import time in a script rather than in a test, so the
suite is where the invariant now lives.
"""

import importlib
import pkgutil
import types

import vintagerisk


def test_no_export_shadows_a_submodule():
    submodules = {m.name for m in pkgutil.iter_modules(vintagerisk.__path__)}
    exported = set(vintagerisk.__all__)
    clash = submodules & exported
    assert not clash, f"exported names shadow submodules: {sorted(clash)}"


def test_every_exported_name_exists():
    for name in vintagerisk.__all__:
        assert hasattr(vintagerisk, name), f"{name} is in __all__ but not defined"


def test_submodules_are_importable_after_package_import():
    for name in ("validate", "coverage", "ingest", "report", "panelmath"):
        module = importlib.import_module(f"vintagerisk.{name}")
        assert isinstance(module, types.ModuleType)


def test_version_is_exposed():
    assert vintagerisk.__version__.count(".") == 2
