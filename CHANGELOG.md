# Changelog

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
