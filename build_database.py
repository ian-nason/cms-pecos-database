#!/usr/bin/env python3
"""Build the names-free CMS PECOS "Order and Referring" eligibility database.

Source: the CMS "Order and Referring : 2026-12-22" snapshot (data.cms.gov), the
weekly PECOS extract of every physician / non-physician practitioner who is of a
type/specialty legally eligible to order and refer in Medicare fee-for-service
and who has a current Medicare enrollment record.

This build is a deliberately *names-free* projection:

* KEPT:    NPI and the five eligibility flags (PARTB, DME, HHA, PMD, HOSPICE),
           verbatim, plus the payload row number for auditability.
* DROPPED: LAST_NAME and FIRST_NAME. They are read only to validate row shape
           and are never written to any output, temp file, or log.

Semantics (documented, never coerced):

* 'Y'  - the provider CAN order/refer for that benefit, as of the snapshot date.
* 'N'  - the provider CANNOT order/refer for that benefit, as of the snapshot date.
* NULL - would mean the flag cell was empty in the payload (none in this
         snapshot; the build records the count). An NPI *absent from the table*
         is a different, third thing: unknown/not listed, NOT 'N'.
* This is a point-in-time snapshot (2026-12-22). A current 'Y' is NOT evidence
  of historical eligibility on any earlier date.

Gates (the build hard-fails on any mismatch):

  GATE A - payload identity: byte size and SHA-256 must equal the pinned values.
  GATE B - structure: exact header; every row has 8 fields; every NPI is 10
           digits; every flag is 'Y', 'N', or '' (empty -> NULL, counted).
  GATE C - baseline reconciliation: row count, distinct-NPI count, duplicate-NPI
           rows and per-flag Y/N/NULL counts must equal the pinned baseline of
           this snapshot (independent Python csv parse).
  GATE D - database equality: DuckDB row count and per-flag GROUP BY counts must
           reproduce GATE C's Python-side counters exactly.

Usage:
    python build_database.py --csv path/to/OrderReferring_20261221.csv \
        --out data/cms-pecos.duckdb [--validation-out evidence/validation.json]
    python build_database.py --download --workdir data/
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

# --- Pinned source identity (DCAT catalog https://data.cms.gov/data.json, ---
# --- dataset "Order and Referring : 2026-12-22", retrieved 2026-12-23).  ---
SOURCE_LANDING_PAGE = (
    "https://data.cms.gov/provider-characteristics/"
    "medicare-provider-supplier-enrollment/order-and-referring"
)
SOURCE_CSV_URL = (
    "https://data.cms.gov/sites/default/files/2026-12/"
    "e6d899e2-52f9-4e6a-8882-b014f1e10a4c/OrderReferring_20261221.csv"
)
DATASET_VIEWER_UUID = "c99b5865-1119-4436-bb80-c5af2773ea1f"   # latest-snapshot API dataset
DATASET_CSV_UUID = "91f8c0e5-ba87-47a5-a235-28df7da774ee"      # this CSV distribution's API dataset
SNAPSHOT_DATE = "2026-12-22"          # DCAT `modified` of the snapshot entry
TEMPORAL_START = "2026-12-13"         # DCAT temporal PeriodOfTime of the extract week
TEMPORAL_END = "2026-12-19"
PAYLOAD_SHA256 = "6e79aed8219c63ebef40232fecd3c9b28e72d18bb9690840a07a65f0f930c759"
PAYLOAD_BYTES = 74_531_842
PAYLOAD_LAST_MODIFIED = "Tue, 22 Dec 2026 19:44:53 GMT"
RETRIEVED = "2026-12-23"
LICENSE_URL = "https://www.usa.gov/government-works"  # DCAT distribution `license`

EXPECTED_HEADER = ["NPI", "LAST_NAME", "FIRST_NAME", "PARTB", "DME", "HHA", "PMD", "HOSPICE"]
FLAG_COLS = ["PARTB", "DME", "HHA", "PMD", "HOSPICE"]
NAME_COL_INDEXES = (1, 2)  # LAST_NAME, FIRST_NAME - validated for shape, never written

# Baseline of this exact payload (independent scan of the pinned CSV, 2026-12-23).
BASELINE = {
    "data_rows": 2_084_490,
    "distinct_npis": 2_084_486,
    "duplicate_npi_values": 4,   # NPIs appearing on 2 rows each
    "duplicate_extra_rows": 4,   # rows beyond the first per duplicated NPI
    "flag_counts": {
        "PARTB":   {"Y": 1_981_734, "N": 102_756, "NULL": 0},
        "DME":     {"Y": 2_061_092, "N": 23_398, "NULL": 0},
        "HHA":     {"Y": 1_707_123, "N": 377_367, "NULL": 0},
        "PMD":     {"Y": 1_632_424, "N": 452_066, "NULL": 0},
        "HOSPICE": {"Y": 1_143_478, "N": 941_012, "NULL": 0},
    },
}


class BuildError(RuntimeError):
    pass


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def validate_header(header: list[str]) -> None:
    if header != EXPECTED_HEADER:
        raise BuildError(f"unexpected payload header: {header!r}")


def validate_row(row: list[str], line_no: int) -> tuple[str, list[str | None]]:
    """Validate one data row; return (npi, [5 flag values with '' -> None]).

    Name fields are checked for presence in the row shape only; their contents
    are never returned, stored, or logged.
    """
    if len(row) != len(EXPECTED_HEADER):
        raise BuildError(f"row {line_no}: expected {len(EXPECTED_HEADER)} fields, got {len(row)}")
    npi = row[0]
    if not (len(npi) == 10 and npi.isdigit()):
        raise BuildError(f"row {line_no}: invalid NPI {npi!r}")
    flags: list[str | None] = []
    for i, col in zip(range(3, 8), FLAG_COLS):
        v = row[i]
        if v == "Y" or v == "N":
            flags.append(v)
        elif v == "":
            flags.append(None)
        else:
            raise BuildError(f"row {line_no}: {col} outside Y/N/empty vocabulary: {v!r}")
    return npi, flags


def verify_payload(csv_path: Path) -> dict:
    """GATE A: the payload on disk must be byte-identical to the pinned snapshot."""
    size = csv_path.stat().st_size
    digest = sha256_file(csv_path)
    report = {
        "path": str(csv_path),
        "bytes": size,
        "bytes_expected": PAYLOAD_BYTES,
        "sha256": digest,
        "sha256_expected": PAYLOAD_SHA256,
    }
    if size != PAYLOAD_BYTES or digest != PAYLOAD_SHA256:
        raise BuildError(
            "GATE A failed - payload is not the pinned 2026-12-22 snapshot: "
            f"bytes {size} (expected {PAYLOAD_BYTES}), sha256 {digest}"
        )
    return report


def parse_and_project(csv_path: Path, projection_out: Path) -> dict:
    """GATE B + C: stream the payload, validate every row, write the names-free
    projection CSV (source_row, npi, 5 flags) and reconcile against BASELINE."""
    flag_counters = {c: Counter() for c in FLAG_COLS}
    npi_counts: Counter[str] = Counter()
    n = 0
    with open(csv_path, newline="", encoding="utf-8") as src, \
            open(projection_out, "w", newline="", encoding="utf-8") as dst:
        reader = csv.reader(src)
        writer = csv.writer(dst)
        validate_header(next(reader))
        writer.writerow(["source_row", "npi", "partb", "dme", "hha", "pmd", "hospice"])
        for row in reader:
            n += 1
            npi, flags = validate_row(row, n)
            npi_counts[npi] += 1
            for col, v in zip(FLAG_COLS, flags):
                flag_counters[col][v if v is not None else "NULL"] += 1
            writer.writerow([n, npi] + ["" if v is None else v for v in flags])

    observed = {
        "data_rows": n,
        "distinct_npis": len(npi_counts),
        "duplicate_npi_values": sum(1 for v in npi_counts.values() if v > 1),
        "duplicate_extra_rows": sum(v - 1 for v in npi_counts.values() if v > 1),
        "flag_counts": {
            c: {k: flag_counters[c].get(k, 0) for k in ("Y", "N", "NULL")} for c in FLAG_COLS
        },
    }
    if observed != BASELINE:
        raise BuildError(
            "GATE C failed - baseline reconciliation mismatch:\n"
            f"  baseline: {json.dumps(BASELINE, sort_keys=True)}\n"
            f"  observed: {json.dumps(observed, sort_keys=True)}"
        )
    return observed


def build_db(projection_csv: Path, out: Path, observed: dict) -> dict:
    import duckdb
    from datapond_build.metadata import (
        build_columns_table, ensure_metadata, export_dictionary, user_tables,
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    con = duckdb.connect(str(out))
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=2")
    con.execute("""
        CREATE TABLE order_referring (
            source_row BIGINT PRIMARY KEY,
            npi VARCHAR NOT NULL,
            partb VARCHAR,
            dme VARCHAR,
            hha VARCHAR,
            pmd VARCHAR,
            hospice VARCHAR
        )""")
    con.execute(
        "COPY order_referring FROM ? (FORMAT CSV, HEADER TRUE, NULLSTR '')",
        [str(projection_csv)],
    )
    con.execute("""
        CREATE TABLE snapshot (
            snapshot_date DATE NOT NULL,
            extract_week_start DATE NOT NULL,
            extract_week_end DATE NOT NULL,
            dataset_title VARCHAR,
            payload_url VARCHAR,
            payload_sha256 VARCHAR,
            payload_bytes BIGINT,
            payload_last_modified VARCHAR,
            retrieved_date DATE,
            data_rows BIGINT,
            distinct_npis BIGINT,
            dataset_viewer_uuid VARCHAR,
            dataset_csv_uuid VARCHAR,
            landing_page VARCHAR,
            license_url VARCHAR
        )""")
    con.execute(
        "INSERT INTO snapshot VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [SNAPSHOT_DATE, TEMPORAL_START, TEMPORAL_END,
         f"Order and Referring : {SNAPSHOT_DATE}",
         SOURCE_CSV_URL, PAYLOAD_SHA256, PAYLOAD_BYTES, PAYLOAD_LAST_MODIFIED,
         RETRIEVED, observed["data_rows"], observed["distinct_npis"],
         DATASET_VIEWER_UUID, DATASET_CSV_UUID, SOURCE_LANDING_PAGE, LICENSE_URL],
    )

    # GATE D: the database must reproduce the Python-side counters exactly.
    db_rows = con.execute("SELECT count(*) FROM order_referring").fetchone()[0]
    db_distinct = con.execute("SELECT count(DISTINCT npi) FROM order_referring").fetchone()[0]
    db_flags = {}
    for col in FLAG_COLS:
        pairs = con.execute(
            f"SELECT coalesce({col.lower()}, 'NULL'), count(*) FROM order_referring GROUP BY 1"
        ).fetchall()
        got = {k: 0 for k in ("Y", "N", "NULL")}
        for k, v in pairs:
            if k not in got:
                raise BuildError(f"GATE D failed - unexpected {col} value in database: {k!r}")
            got[k] = v
        db_flags[col] = got
    db_observed = {
        "data_rows": db_rows,
        "distinct_npis": db_distinct,
        "flag_counts": db_flags,
    }
    want = {
        "data_rows": observed["data_rows"],
        "distinct_npis": observed["distinct_npis"],
        "flag_counts": observed["flag_counts"],
    }
    if db_observed != want:
        raise BuildError(
            "GATE D failed - database does not reproduce the parse counters:\n"
            f"  parse: {json.dumps(want, sort_keys=True)}\n"
            f"  db:    {json.dumps(db_observed, sort_keys=True)}"
        )

    descriptions = {
        "order_referring": (
            "Names-free projection of the CMS PECOS Order and Referring snapshot of "
            f"{SNAPSHOT_DATE}: one row per payload data row (source_row = position in the "
            "source CSV), with the provider NPI and the five verbatim eligibility flags. "
            "Y = can order/refer, N = cannot, NULL = flag cell empty in the payload (none "
            "in this snapshot). An NPI absent from this table is unknown/not listed - NOT 'N'. "
            "Point-in-time only: a current Y is not historical eligibility. LAST_NAME/"
            "FIRST_NAME are excluded by design. NPI is not unique: 4 NPIs appear on 2 rows."
        ),
        "snapshot": (
            "Single-row provenance for this snapshot: snapshot date, PECOS extract week, "
            "pinned payload URL/SHA-256/bytes, retrieval date, row counts, CMS dataset "
            "UUIDs, landing page and license URL."
        ),
    }
    tables = user_tables(con)
    ensure_metadata(con, descriptions=descriptions, tables=tables,
                    source_url=SOURCE_LANDING_PAGE,
                    license="Public domain (US government work)",
                    replace=True)
    build_columns_table(con, join_hints={}, tables=tables, quiet=True)
    export_dictionary(con, Path(__file__).resolve().parent / "DICTIONARY.md",
                      title=f"CMS PECOS Order and Referring ({SNAPSHOT_DATE}, names-free) Data Dictionary",
                      tables=tables, style="registry")
    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables}
    con.execute("CHECKPOINT")
    con.close()
    return counts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", type=Path, help="path to the pinned OrderReferring CSV")
    ap.add_argument("--download", action="store_true",
                    help="download the pinned payload into --workdir first")
    ap.add_argument("--workdir", type=Path, default=Path("data"))
    ap.add_argument("--out", type=Path, default=None, help="output .duckdb path")
    ap.add_argument("--validation-out", type=Path, default=None)
    a = ap.parse_args(argv)

    csv_path = a.csv
    a.workdir.mkdir(parents=True, exist_ok=True)
    if a.download:
        import urllib.request
        csv_path = a.workdir / SOURCE_CSV_URL.rsplit("/", 1)[-1]
        print(f"downloading {SOURCE_CSV_URL}")
        req = urllib.request.Request(SOURCE_CSV_URL)
        with urllib.request.urlopen(req, timeout=300) as r, open(csv_path, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
                if f.tell() > (1 << 30):
                    raise BuildError("payload exceeded the 1 GiB download cap")
    if csv_path is None or not csv_path.exists():
        print("error: provide --csv PATH or --download", file=sys.stderr)
        return 2

    out = a.out or (a.workdir / "cms-pecos.duckdb")
    projection_csv = a.workdir / "projection.csv"
    report = {
        "snapshot_date": SNAPSHOT_DATE,
        "source_csv_url": SOURCE_CSV_URL,
        "landing_page": SOURCE_LANDING_PAGE,
        "license_url": LICENSE_URL,
    }
    try:
        report["payload"] = verify_payload(csv_path)
        observed = parse_and_project(csv_path, projection_csv)
        report["reconciliation"] = {"baseline": BASELINE, "observed": observed, "reconciled": True}
        report["table_counts"] = build_db(projection_csv, out, observed)
        report["output"] = str(out)
        report["status"] = "ok"
        rc = 0
    except BuildError as e:
        report["status"] = "failed"
        report["error"] = str(e)
        rc = 1
    finally:
        if projection_csv.exists():
            projection_csv.unlink()
    if a.validation_out:
        a.validation_out.parent.mkdir(parents=True, exist_ok=True)
        a.validation_out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print("BUILD OK -> " + str(out) if rc == 0 else "BUILD FAILED",
          file=sys.stdout if rc == 0 else sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
