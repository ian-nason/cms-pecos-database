# CMS PECOS Order and Referring Database (names-free, snapshot 2026-12-11)

A names-free projection of the CMS PECOS **Order and Referring** dataset — the
weekly extract of every physician and non-physician practitioner who is of a
type/specialty legally eligible to order and refer in Medicare fee-for-service
and who has a current Medicare enrollment record — as a single queryable DuckDB
database.

| Database table | Contents | Rows |
|---|---|---:|
| `order_referring` | NPI + verbatim PARTB/DME/HHA/PMD/HOSPICE flags, one row per payload data row | 2,081,389 |
| `snapshot` | Provenance: snapshot date, extract week, payload URL/SHA-256, counts, license | 1 |

Source: [CMS Order and Referring](https://data.cms.gov/provider-characteristics/medicare-provider-supplier-enrollment/order-and-referring),
snapshot **Order and Referring : 2026-12-11** (PECOS extract week 2026-11-29 to
2026-12-05), CSV `OrderReferring_20261210.csv`
(SHA-256 `df59f66636264808de34d2bff887c60ee4e93b6c925b73863080178e494c53da`,
74,419,562 bytes, Last-Modified `Fri, 11 Dec 2026 17:01:43 GMT`, retrieved
December 20, 2026 from the CMS DCAT catalog `https://data.cms.gov/data.json`).

## Names-free by design

The source CSV carries `NPI, LAST_NAME, FIRST_NAME, PARTB, DME, HHA, PMD,
HOSPICE`. This build **excludes `LAST_NAME` and `FIRST_NAME` entirely**: they
are read only to validate row shape and are never written to the database, any
temp file, or any log. Provider identity lookup belongs to NPPES/NPI registries;
this dataset answers one question only — *could this NPI order/refer for this
benefit as of the snapshot date*.

## Semantics: NULL, N, and Y are three different things

- **`Y`** — the provider CAN order/refer for that benefit, *as of 2026-12-11*.
- **`N`** — the provider is listed but CANNOT order/refer for that benefit.
- **`NULL`** — the flag cell was empty in the payload. This snapshot contains
  **zero** empty flag cells; the column is nullable so a future snapshot's empty
  cell would survive as NULL instead of being coerced.
- **Absent NPI** — an NPI that does not appear in `order_referring` at all is
  *unknown / not listed* (not enrolled, not of an eligible type, deactivated,
  ...). When you `LEFT JOIN` your NPI list against this table, treat unmatched
  rows as unknown — **never** as `N`.

Nothing is coerced: flags are stored verbatim (`Y`/`N` text), not booleans.

## Single-snapshot: a current Y is not historical eligibility

This is a **point-in-time snapshot** dated 2026-12-11. CMS republishes this
dataset (approximately weekly) and does not version provider history in it. A
`Y` here does **not** establish that the provider could order/refer on any
earlier date (e.g. a claim's date of service), and an `N`/absence here does not
establish past ineligibility. For date-of-service adjudication you need the
snapshot in force on that date.

## Known quirk: NPI is not unique

4 NPIs appear on 2 payload rows each (hence 2,081,389 rows over 2,081,385
distinct NPIs), and one of them carries conflicting `PARTB` values (`N` on one
row, `Y` on the other). The projection preserves the payload row-for-row —
`source_row` is the 1-based position in the source CSV — rather than silently
deduplicating:

```sql
SELECT npi, count(*) AS rows_in_payload,
       count(DISTINCT (partb, dme, hha, pmd, hospice)) AS distinct_flag_sets
FROM db.order_referring GROUP BY npi HAVING count(*) > 1;
```

## Useful queries

```sql
ATTACH 'https://huggingface.co/datasets/Nason/cms-pecos-database/resolve/<REVISION>/cms-pecos.duckdb'
    AS db (READ_ONLY);

-- Eligibility profile of the snapshot
SELECT partb, dme, hha, pmd, hospice, count(*) AS providers
FROM db.order_referring GROUP BY ALL ORDER BY providers DESC;

-- Can a specific NPI order DME? (NULL result row = unknown, not N)
SELECT npi, dme FROM db.order_referring WHERE npi = '1417051921';

-- Join your claim NPIs: unmatched means UNKNOWN, never N
SELECT c.npi, orf.dme,
       CASE WHEN orf.npi IS NULL THEN 'unknown (not in snapshot)'
            WHEN orf.dme = 'Y' THEN 'eligible as of 2026-12-11'
            ELSE 'listed, not DME-eligible' END AS dme_status
FROM my_claims c LEFT JOIN db.order_referring orf USING (npi);

-- Provenance
SELECT * FROM db.snapshot;
```

## Build gates

`build_database.py` hard-fails unless all of the following reconcile:

- **GATE A** — payload identity: byte size and SHA-256 equal the pinned values.
- **GATE B** — structure: exact 8-column header; 10-digit NPIs; flag vocabulary
  closed over `Y` / `N` / empty.
- **GATE C** — baseline: row count 2,081,389; 2,081,385 distinct NPIs; 4
  duplicated NPIs; exact per-flag Y/N/NULL counts (independent Python parse).
- **GATE D** — the built DuckDB reproduces GATE C's counters exactly (row count,
  distinct NPIs, per-flag GROUP BY).

The real-run receipt is `evidence/validation.json`.

## Rights

The CMS DCAT catalog entry licenses this distribution as
[U.S. government works](https://www.usa.gov/government-works) (checked
2026-12-20; the page redirects to `https://www.usa.gov/government-copyright`):
works created by U.S. government employees as part of official duties are not
subject to copyright (17 U.S.C. § 105) and may be used and redistributed. The
dataset is published by the CMS Office of Enterprise Data and Analytics with
`accessLevel: public`. This projection additionally removes the name columns,
keeping only the NPI (a public identifier) and eligibility flags.

## Reproducing

```bash
python build_database.py --download --workdir data/ \
    --validation-out evidence/validation.json
# or with a pre-downloaded payload:
python build_database.py --csv path/to/OrderReferring_20261210.csv --out data/cms-pecos.duckdb
```

Requires Python 3.12+, `duckdb`, and
[`datapond-build`](https://github.com/ian-nason/datapond-build) 0.1.5 (metadata
tables, DICTIONARY export, exact-identity HF publication). Tests: `pytest tests/`.
