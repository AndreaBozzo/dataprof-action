"""Resolve the ``dataprof-version`` input to one version on PyPI.

- ``MAJOR.MINOR`` (the default, e.g. ``0.15``): the newest stable patch of that
  series that has files on PyPI and is not yanked, so patch releases reach
  users without a new Action release.
- ``latest``: PyPI's current version.
- Anything else: used as given (an exact version or pre-release).

Prints the version on stdout. Runs with the runner's Python before dataprof is
installed, so it uses the standard library only.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from collections.abc import Mapping, Sequence
from typing import Any

PYPI_URL = "https://pypi.org/pypi/dataprof/json"
SERIES = re.compile(r"^(\d+)\.(\d+)$")
STABLE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class ResolveError(Exception):
    """The input names no version this script can resolve."""


def series_of(requested: str) -> tuple[int, int] | None:
    """Return ``(major, minor)`` for a ``MAJOR.MINOR`` input, else None."""
    match = SERIES.match(requested)
    return (int(match[1]), int(match[2])) if match else None


def _installable(files: Sequence[Mapping[str, Any]]) -> bool:
    return any(not file.get("yanked", False) for file in files)


def newest_in_series(series: tuple[int, int], releases: Mapping[str, Sequence[Any]]) -> str:
    """Pick the newest stable, installable ``major.minor.patch`` of ``series``."""
    best: tuple[int, int, int] | None = None
    for version, files in releases.items():
        match = STABLE.match(version)
        if not match:
            continue
        numbers = (int(match[1]), int(match[2]), int(match[3]))
        if numbers[:2] != series or not _installable(files):
            continue
        if best is None or numbers > best:
            best = numbers
    if best is None:
        raise ResolveError(
            f"no stable dataprof {series[0]}.{series[1]}.x release on PyPI; "
            "set dataprof-version to an exact version"
        )
    return ".".join(map(str, best))


def resolve(requested: str, metadata: Mapping[str, Any] | None) -> str:
    """Resolve ``requested`` against PyPI ``metadata`` (None when not needed)."""
    requested = requested.strip()
    series = series_of(requested)
    if series is None and requested != "latest":
        return requested
    if metadata is None:
        raise ResolveError("PyPI metadata is needed to resolve " + repr(requested))
    if series is None:
        return str(metadata["info"]["version"])
    return newest_in_series(series, metadata.get("releases", {}))


def _fetch() -> Mapping[str, Any]:
    with urllib.request.urlopen(PYPI_URL, timeout=30) as resp:
        return json.load(resp)


def main(argv: Sequence[str]) -> int:
    requested = argv[1] if len(argv) > 1 else ""
    if not requested.strip():
        print("::error::dataprof-version is empty", file=sys.stderr)
        return 1
    needs_pypi = requested.strip() == "latest" or series_of(requested.strip()) is not None
    try:
        version = resolve(requested, _fetch() if needs_pypi else None)
    except (ResolveError, OSError, ValueError, KeyError) as exc:
        print(f"::error::Could not resolve dataprof-version {requested!r}: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
