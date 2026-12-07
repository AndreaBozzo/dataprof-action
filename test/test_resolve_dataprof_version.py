"""Tests for resolving the dataprof-version input."""

from __future__ import annotations

import pytest
import resolve_dataprof_version as rv

FILE = [{"filename": "dataprof.whl", "yanked": False}]
YANKED = [{"filename": "dataprof.whl", "yanked": True}]

METADATA = {
    "info": {"version": "0.16.0"},
    "releases": {
        "0.14.0": FILE,
        "0.14.1": FILE,
        "0.15.0": FILE,
        "0.15.1": FILE,
        "0.15.2rc1": FILE,
        "0.15.3": YANKED,
        "0.15.9": FILE,
        "0.15.10": FILE,
        "0.15.11": [],
        "0.15.12rc1": FILE,
        "0.16.0": FILE,
    },
}


def test_a_series_resolves_to_its_newest_stable_installable_patch() -> None:
    # 0.15.10 beats 0.15.9 numerically; the pre-releases, the yanked 0.15.3
    # and the file-less 0.15.11 are skipped; 0.16.0 is another series.
    assert rv.resolve("0.15", METADATA) == "0.15.10"
    assert rv.resolve("0.14", METADATA) == "0.14.1"


def test_latest_is_pypi_current_version() -> None:
    assert rv.resolve("latest", METADATA) == "0.16.0"


@pytest.mark.parametrize("requested", ["0.15.0", "0.15.2rc1", "1.0.0"])
def test_an_exact_version_is_used_as_given_without_pypi(requested: str) -> None:
    assert rv.resolve(requested, None) == requested


def test_a_series_with_no_stable_release_is_an_error() -> None:
    with pytest.raises(rv.ResolveError, match="0.17.x"):
        rv.resolve("0.17", METADATA)


def test_surrounding_whitespace_is_ignored() -> None:
    assert rv.resolve(" 0.15 ", METADATA) == "0.15.10"
