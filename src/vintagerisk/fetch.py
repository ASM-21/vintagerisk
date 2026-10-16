"""Cached, hash-verified fetching of pinned upstream files.

No upstream bytes live in this repo. :func:`fetch` downloads a pinned source into
``data/cache/`` once and refuses to hand back anything whose sha256 does not match
:mod:`vintagerisk.sources`. A corrupted or silently-updated upstream file
therefore fails the build instead of quietly moving a headline number.
"""

from __future__ import annotations

import hashlib
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from .sources import SOURCES, Source

USER_AGENT = "vintagerisk/0.1 (+https://github.com/)"


class HashMismatch(RuntimeError):
    """Raised when a downloaded file does not match its pinned sha256."""


def cache_dir() -> Path:
    """Directory holding fetched upstream files (override with ``REL_CACHE``)."""
    env = os.environ.get("REL_CACHE")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "data" / "cache"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(src: Source, dest: Path, *, attempts: int = 4) -> None:
    """Fetch with bounded exponential backoff.

    A cold build pulls 51 files; a single transient failure previously aborted
    the whole run and left the cache half-populated. Retries are bounded and the
    final failure still propagates, because a source that is genuinely gone
    should stop the build rather than be skipped.
    """
    req = urllib.request.Request(src.url, headers={"User-Agent": USER_AGENT})
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                payload = resp.read()
            break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = exc
            if attempt == attempts - 1:
                raise RuntimeError(
                    f"failed to fetch {src.key} from {src.url} after {attempts} attempts"
                ) from last
            time.sleep(2.0**attempt)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(payload)
    tmp.replace(dest)


def fetch(key: str, *, allow_download: bool = True) -> Path:
    """Return a local path to pinned source ``key``, downloading if needed.

    Raises :class:`HashMismatch` if the bytes on disk do not match the pin. A
    mismatching cached file is moved aside rather than deleted so it can be
    inspected.
    """
    if key not in SOURCES:
        raise KeyError(f"unknown source {key!r}; known: {sorted(SOURCES)[:5]}...")
    src = SOURCES[key]
    dest = cache_dir() / src.filename

    if not dest.exists():
        if not allow_download:
            raise FileNotFoundError(
                f"{dest} missing and downloads disabled; run scripts/build_all.py"
            )
        _download(src, dest)

    got = sha256_of(dest)
    if got != src.sha256:
        bad = dest.with_suffix(dest.suffix + ".mismatch")
        dest.replace(bad)
        raise HashMismatch(
            f"{key}: expected sha256 {src.sha256}, got {got}. "
            f"Offending file kept at {bad}. Upstream {src.url} may have changed."
        )
    return dest


def have(key: str) -> bool:
    """True if ``key`` is already cached and hash-clean (never downloads)."""
    src = SOURCES[key]
    dest = cache_dir() / src.filename
    return dest.exists() and sha256_of(dest) == src.sha256


def fetch_all(keys=None, *, verbose: bool = True) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for key in keys or SOURCES:
        out[key] = fetch(key)
        if verbose:
            print(f"  ok  {key}")
    return out
