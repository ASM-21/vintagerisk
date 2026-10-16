import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vintagerisk import fetch  # noqa: E402
from vintagerisk.sources import SOURCES  # noqa: E402

RESULTS = ROOT / "results"


def _cache_ready() -> bool:
    return all((fetch.cache_dir() / s.filename).exists() for s in SOURCES.values())


needs_data = pytest.mark.skipif(
    not _cache_ready(),
    reason="upstream cache absent; run `python scripts/build_all.py` first",
)
needs_results = pytest.mark.skipif(
    not (RESULTS / "track3_stretch_reversion.json").exists(),
    reason="results absent; run `python scripts/build_all.py` first",
)
