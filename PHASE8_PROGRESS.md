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

## Analytics after a97db1b

report_trends.py, business_api.py and Dashboard.tsx add equal-length previous-period comparisons, day/week distributions, property and client counts, duration coverage, inventory changes, recorded requests and combinations. demand_counts stores only day/location/controlled tags/count when the user submits the form. No tracking of searches. Zero baselines show no growth percentage. Excel includes filter details, distributions and request rows. PDF includes page headings and comparisons. Revert code to disable collection and preserve the additive table. Verified 54 backend passes, two skips and a Chrome comparison plus opt-in submission on a disposable database. No inferred revenue, acquisition dates, demand before collection or precise request coordinates.

## Historical analysis after 3e49eaa

Dashboard → Verify property features and listing date stores confirmed site facts in the additive inventory_reviews table, guarded by revision checks. Supply calculations distinguish missing reviews from verified absence. Monthly conversion counts distinct confirmed clients among distinct clients with completed appointments, grouped by scheduled month. Sales use only documented listing or return-to-available dates. The request forecast is a simple moving average, conditional on three full months of positive counts. It is an estimate of logged requests and cannot predict signed transactions. Export worksheets and PDF use the same calculations. 60 local tests passed including empty and incomplete history, duplicate client counts, stale edits, and production middleware with separate signed fixture accounts. Restore the prior code to disable the review UI without deleting the table.
