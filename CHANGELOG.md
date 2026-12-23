# Changelog

## 2026-12-23 — snapshot refresh (2026-12-22, extract week 2026-12-13..2026-12-19)

- Rebuilt from the CMS "Order and Referring : 2026-12-22" snapshot
  (OrderReferring_20261221.csv, 74,531,842 bytes, SHA-256 6e79aed8...,
  Last-Modified 2026-12-22T19:44:53 GMT; CSV dataset UUID
  91f8c0e5-ba87-47a5-a235-28df7da774ee).
- `order_referring`: 2,084,490 rows, 2,084,486 distinct NPIs (4 NPIs on 2 rows
  each); all five flags remain strictly Y/N (zero empty cells).
- Decomposition of the net +3,101 rows versus the published 2026-12-11
  snapshot (revision faaadda8): **+3,726 NPIs added, 625 removed, 1,370 common
  NPIs changed eligibility** (PARTB 1,314; HHA 1,053; HOSPICE 719; PMD 47;
  DME 1 — both directions, e.g. PARTB 475 N->Y / 839 Y->N).
- The projection remains names-free: LAST_NAME/FIRST_NAME are validated for
  row shape only and never written to any output, temp file or log.

## 2026-12-20 — initial release (snapshot 2026-12-11)

- New dataset `cms-pecos`: names-free projection of the CMS PECOS "Order and
  Referring" snapshot of 2026-12-11 (extract week 2026-11-29 .. 2026-12-05).
- `order_referring`: 2,081,389 rows (2,081,385 distinct NPIs; 4 NPIs on 2 rows
  each), columns `source_row, npi, partb, dme, hha, pmd, hospice`; flags
  verbatim Y/N, nullable; LAST_NAME/FIRST_NAME excluded by design.
- `snapshot`: single-row provenance (payload URL, SHA-256
  `df59f66636264808de34d2bff887c60ee4e93b6c925b73863080178e494c53da`,
  74,419,562 bytes, retrieval date, counts, license URL).
- Build gates: pinned payload hash/size, closed flag vocabulary, baseline
  reconciliation of all counts, and DuckDB-vs-parser equality.
