# Phase 8 — Analytics dashboard

Specification: shared V3.0 document sections 8.1–8.12.
Depends on verified Phase 6/7 checkpoints. Intended branch:
feature/phase8-analytics, with dependent base documented before publication.

## Work chunks

1. Read-only metric service, definitions, source coverage and invariant tests.
2. Consistent shared date/location/status filters and drill-down record lists.
3. Inventory/client/meeting/sales/demand charts and geographic aggregation.
4. Offline verified business summaries and unavailable-data disclosures.
5. Filter-consistent PDF/Excel exports, privacy controls and injection tests.
6. Empty/large-data tests, measured performance, renders and documentation.

Initial metric/UI drafts exist but are not yet verified. Unknown dates, prices,
revenue, verified locations and historical cohorts must never be fabricated.

## Reporting service based on 10ff464

business_metrics.py and business_api.py project current cohorts and dated ledger activity without schema changes. PDF and XLSX use identical filters. Install requirements.txt for export dependencies. Tests passed for duplicate sales, unknown dates, empty denominators, workbook inventory reconciliation and PDF generation. Backend 51 passed, two model tests skipped.

## Dashboard after c5bb841

Dashboard.tsx, main.tsx, WorkspaceControls.tsx and premium.css add View → Analytics, preset and combined filters, searchable drill-downs, zoom-dependent offline property clusters and downloads. Typecheck and build passed. Isolated Chrome smoke check showed no page overflow at 1440, 390 or 320 pixels. Dashboard rendered with 19 undated sold demo properties excluded from dated sales. Bundle exceeds 500 kB. Period deltas, opt-in demand collection, full accessibility and detailed export layout validation remain open. To recover the prior UI, switch to feature/phase7-premium-ui. No database migration required for analytics.
