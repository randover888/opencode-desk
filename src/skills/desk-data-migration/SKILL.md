---
name: desk-data-migration
description: Plan or implement a local data or SQLite schema migration with recovery and compatibility checks.
---

Inspect the actual current schema and version markers and check how concurrent readers open the store. Use a disposable copy or fixture to reproduce the prior version. Preserve the original store. Specify transaction boundaries and a recovery procedure for an interrupted migration. Verify old rows, constraints, indexes, missing values and re-running the upgrade. Compare before and after counts. Only apply to live data on explicit request.
