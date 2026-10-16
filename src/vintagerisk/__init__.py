"""vintagerisk: metro-level tests of US housing folk wisdom against public data.

Quick start::

    from vintagerisk import metro_brief, metro_panel

    print(metro_brief("Austin, TX").to_markdown())   # evidence on one metro
    panel = metro_panel()                            # 218k metro-months, validated

The panel is assembled at runtime from pinned, hash-verified public sources; the
first call downloads about 80 MB and caches it. See FINDINGS.md for results and
NOTICE for the originating publisher of every series.

What this library does not do is forecast. The synthesis track found that metro
rankings decay sharply across regimes, so the briefs report where a metro stands
and what past buyers there experienced, and stop.
"""

from .ingest import (
    long_rent_series,
    metro_panel,
    mortgage_rates,
    permits,
    qcew_metro,
    regular_panel,
)
from .property import coverage as panel_coverage

# Two property helpers are re-exported under distinct names on purpose.
# `vintagerisk.validate` and `vintagerisk.coverage` are both MODULES, and
# binding a same-named function at package level shadows the module for
# `from vintagerisk import validate`. `tests/test_api.py` guards this.
from .property import price_to_rent
from .property import validate as validate_panel
from .report import MetroNotFound, available_metros, metro_brief, resolve_metro

__version__ = "1.0.0"

__all__ = [
    "MetroNotFound",
    "available_metros",
    "panel_coverage",
    "long_rent_series",
    "metro_brief",
    "metro_panel",
    "mortgage_rates",
    "permits",
    "price_to_rent",
    "qcew_metro",
    "regular_panel",
    "resolve_metro",
    "validate_panel",
]
