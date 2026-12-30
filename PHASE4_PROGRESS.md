# Phase 4 · Geospatial progress

## 00 · Recovery
Fetched GitHub and verified the clean Phase 3 tip db0ac4e45929ee2da9f65b7ce1a82c80e45e2162 with integrated workspace, calendar and reports. No newer Phase 3 commit. Created feature/phase4-geospatial at that tip. Run git status and git log before resuming. Never push main or modify the original backup. Use D-drive tmp and disposable databases, cloud budgets off. No new dependencies yet.

Next steps are preservation hashes, private geographical audit, provenance and review services, map and assistant integration, benchmarks, documentation and verified publication. Preserve uncertainty throughout.

## 01 · Inventory and private audit
- Created tmp/phase4-inventory.json (525 SHA-256 hashes) and tmp/p4qa with SQLite backup before changing functionality. Database checkpointed, integrity OK. scripts/geo_audit.py wrote tmp/geo-private/audit.json and separate footer crops. All originals and generated copies match stored bytes. 100 listing estimates, no original EXIF GPS or dates, 83 unique points, 13 repeated groups, no contained pins or verified parcel links. PHOTO identifiers are listing labels. Reference clients are a demo mapping, not evidence.
- All 96 valid polygons match the auction archive, 96 interior pins, zero overlaps above 0.01 m² and 62 area differences over 10%. Existing 52 clients and 62 meetings. Installed pyproj 3.7.2, pyshp 3.2.0, defusedxml 0.7.1 and pillow-heif 1.9.0. pip check passed. D free 138 GB, about 2.1 GB RAM available. No full GIS server required.
- Public citywide OSM query returned 11,772 named features under ODbL, stored in ignored tmp/p4-osm.json. No private inputs sent. Updated requirements.txt, CI and .gitignore. Next build geometry, review, EXIF, spatial retrieval and UI.

## 02 · Geometry and provenance (inventory commit 33af2d6)
Added geo_core, geo_store, geo_footer, geo_api, scripts/geo_import and tests/test_geo_core. Integrated server, store and api.ts. Lazy append-only SQLite history, stale revision guards, explicit review, original-byte EXIF parsing, separate footer exports, interior markers and reversible links. Never infer a parcel from containment alone. Four core tests passed, including JPEG/PNG, hole, correction, rollback, stale and duplicate cases. Validated 96 KMZ shapes on D. Loaded disposable state and generated one separate footer. Remaining tasks include search, map tools, upload UI, regression, browser, docs and push.

## 03 · Retrieval (previous commit 11e395d)
Implemented local OSM normalization, cached STRtree retrieval, WGS84 ranking, explicit opt-in OSRM, shared voice/text spatial turns and route heuristics in geo_search, geo_dialogue, geo_routes, geo_api, meeting_plans, dialogue, server, geo_store and scripts/geo_landmarks. 11,772 named local features with source references and dates. OpenStreetMap ODbL attribution required. Added tests/test_geo_search including random locations, dynamic changes, six language variants, stale data, fallback and mocked routes.
- Preserved existing explicit CRM IDs and unassigned listing labels. Fixed Park/layout ambiguity, compound availability handling, accidental classification of visual adjectives and round trips of read-only site fields. Core backend 68/68 then 4 additional search tests passed. Legacy intents 698/698 on rerun. Phase 2 frozen 58/60, previous ambiguity cases 52 and 53 remain. Generated unknowns 200/200, stress 1,520 turns with zero writes/errors. Voice text 38/40 clean, 50 mutation pairs passed. Phase 1 evaluation completed.
- Next finish map, camera, Chrome verification, benchmark and docs. Use tmp/p4qa for all tests. Satellite imagery returned on normal browser view only. No OSM tiles archived.
