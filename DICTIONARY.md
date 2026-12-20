# CMS PECOS Order and Referring (2026-12-11, names-free) Data Dictionary

## order_referring

Names-free projection of the CMS PECOS Order and Referring snapshot of 2026-12-11: one row per payload data row (source_row = position in the source CSV), with the provider NPI and the five verbatim eligibility flags. Y = can order/refer, N = cannot, NULL = flag cell empty in the payload (none in this snapshot). An NPI absent from this table is unknown/not listed - NOT 'N'. Point-in-time only: a current Y is not historical eligibility. LAST_NAME/FIRST_NAME are excluded by design. NPI is not unique: 4 NPIs appear on 2 rows.

Rows: 2,081,389

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| source_row | BIGINT | 0.0% | 1 |  |
| npi | VARCHAR | 0.0% | 1003000126 |  |
| partb | VARCHAR | 0.0% | N |  |
| dme | VARCHAR | 0.0% | N |  |
| hha | VARCHAR | 0.0% | N |  |
| pmd | VARCHAR | 0.0% | N |  |
| hospice | VARCHAR | 0.0% | N |  |

## snapshot

Single-row provenance for this snapshot: snapshot date, PECOS extract week, pinned payload URL/SHA-256/bytes, retrieval date, row counts, CMS dataset UUIDs, landing page and license URL.

Rows: 1

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| snapshot_date | DATE | 0.0% | 2026-12-11 |  |
| extract_week_start | DATE | 0.0% | 2026-11-29 |  |
| extract_week_end | DATE | 0.0% | 2026-12-05 |  |
| dataset_title | VARCHAR | 0.0% | Order and Referring : 2026-12-11 |  |
| payload_url | VARCHAR | 0.0% | https://data.cms.gov/sites/default/files/2026-12/5cbb36b7-d149-4542-bb46-9436... |  |
| payload_sha256 | VARCHAR | 0.0% | df59f66636264808de34d2bff887c60ee4e93b6c925b73863080178e494c53da |  |
| payload_bytes | BIGINT | 0.0% | 74419562 |  |
| payload_last_modified | VARCHAR | 0.0% | Fri, 11 Dec 2026 17:01:43 GMT |  |
| retrieved_date | DATE | 0.0% | 2026-12-20 |  |
| data_rows | BIGINT | 0.0% | 2081389 |  |
| distinct_npis | BIGINT | 0.0% | 2081385 |  |
| dataset_viewer_uuid | VARCHAR | 0.0% | c99b5865-1119-4436-bb80-c5af2773ea1f |  |
| dataset_csv_uuid | VARCHAR | 0.0% | 45c3fcf0-4feb-4362-b2a0-2fad31bd4505 |  |
| landing_page | VARCHAR | 0.0% | https://data.cms.gov/provider-characteristics/medicare-provider-supplier-enro... |  |
| license_url | VARCHAR | 0.0% | https://www.usa.gov/government-works |  |
