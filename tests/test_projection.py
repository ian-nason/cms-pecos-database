"""Unit tests for the names-free PECOS projection validators."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from build_database import (  # noqa: E402
    BASELINE, BuildError, EXPECTED_HEADER, FLAG_COLS, validate_header, validate_row,
)

GOOD = ["1234567890", "DOE", "JANE", "Y", "N", "Y", "N", "Y"]


def test_header_exact():
    validate_header(list(EXPECTED_HEADER))


def test_header_rejects_reorder():
    h = list(EXPECTED_HEADER)
    h[3], h[4] = h[4], h[3]
    with pytest.raises(BuildError):
        validate_header(h)


def test_header_rejects_missing_names_column():
    with pytest.raises(BuildError):
        validate_header(["NPI", "PARTB", "DME", "HHA", "PMD", "HOSPICE"])


def test_good_row_projects_flags_only():
    npi, flags = validate_row(GOOD, 1)
    assert npi == "1234567890"
    assert flags == ["Y", "N", "Y", "N", "Y"]
    # Names must not leak into the projection.
    assert "DOE" not in flags and "JANE" not in flags


def test_empty_flag_becomes_none_not_n():
    row = list(GOOD)
    row[4] = ""
    _, flags = validate_row(row, 1)
    assert flags[1] is None
    assert flags[1] != "N"


def test_flag_vocabulary_is_closed():
    for bad in ("y", "n", "YES", "0", "1", " Y"):
        row = list(GOOD)
        row[7] = bad
        with pytest.raises(BuildError):
            validate_row(row, 1)


def test_npi_must_be_ten_digits():
    for bad in ("123456789", "12345678901", "12345678X0", ""):
        row = list(GOOD)
        row[0] = bad
        with pytest.raises(BuildError):
            validate_row(row, 1)


def test_row_width_enforced():
    with pytest.raises(BuildError):
        validate_row(GOOD[:-1], 1)
    with pytest.raises(BuildError):
        validate_row(GOOD + ["extra"], 1)


def test_baseline_internally_consistent():
    rows = BASELINE["data_rows"]
    assert BASELINE["distinct_npis"] + BASELINE["duplicate_extra_rows"] == rows
    for col in FLAG_COLS:
        c = BASELINE["flag_counts"][col]
        assert c["Y"] + c["N"] + c["NULL"] == rows
