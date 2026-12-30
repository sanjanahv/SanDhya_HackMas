# FlowFiles V3.0 · Phase 1 progress

Resume from the latest verified checkpoint below. Check git status and local tmp artifacts first. Use D-env.cmd or equivalent D-only caches, PYTHON_DOTENV_DISABLED=1, FLOW_CLOUD_DAILY_CALLS=0 and disposable FLOW_DATA under tmp for tests. Never run migrations on live storage during evaluation.

## 01 · Verified preparation
- Clean V2.0 5f5998755086c09b2cf23a1133890aec09351b92 on main tracking origin/main, matched remote. Created feature/v3-multimodal-ai.
- Inspected CLIP frame/crops, DETR, trained attribute heads, language model, constraints, assistant grounding, jobs, storage, checksums and UI. Existing visual search returns relative neighbours. Keep legacy ranking for comparison.
- Ryzen 5 5500U, 12 logical processors, Radeon integrated graphics, 16.46 GB visible RAM, 2.80 GB available at inspection, 142.39 GB free on D. Choose bounded CPU inference.
- SQLite integrity ok. SHA-256 inventory of 301 storage files saved privately at tmp/v3-baseline.json. No runtime tests yet.
- Next: offline OCR, versioned enrichment, evidence retrieval, UI, isolated regressions and benchmark, renders, final preservation scan, documentation and branch push. No independent labelled photo set established.

## 02 · Offline extraction checkpoint
- Installed pinned OCR packages on D. SHA-256 checked Tesseract data. English sign smoke read SITE 145. Three-language accuracy is not established.
- Added observation schema, progress reporting, original-only extraction and resumable copy reindexer. Started tmp/v3gallery copy, 10/100 verified via tmp/v3reindex.log. Resume with python scripts/reindex_photos.py tmp/v3gallery only if incomplete.
- Independently inspected four held-out local images and four external sample photographs. Next integrate ranking, UI, and test on isolated data.

## 03 · Gallery, search and UI checkpoint
- All 100 originals indexed on the separate tmp/v3gallery copy in 281.09 s with zero failures. Live storage unchanged by design.
- Added constraint decomposition, 2D evidence, conservative labels, explanations, overlays, progress and follow-up context. Typecheck and build succeeded. Calendar 5/5 and backend hardening 21/21 passed. verify.py, test_seven.py, check_assistant.py and landmark_test.py completed.
- Initial intent suite caught missing-ledger precedence and an obsolete assertion demanding hits for unverifiable interactions. Fixed precedence and required unconfirmed suggestions only for that case. 698 checks passed before stale revision in repeated sale test. Updated sequential editor fixture to fetch current revision, awaiting rerun.
- Bulk interruption probe and browser regressions started. Inspect tmp/v3bulk.log and tmp/v3runs.txt before resuming. Next benchmark, verify renders and complete release checks.

## 04 · Restart, UI and evaluation
- Intent regression passed 698 checks plus the sale lifecycle. All three original Playwright suites passed with disposable profiles outside the browser-restricted sandbox. An updated no-match assertion in test.mjs needs a final run.
- Bulk recovery passed in 83.91 s. All 30 synthetic signs read exactly. Duplicate, corrupt input, second restart and integrity checks passed. Feature sidecar published locally from 100 enriched copies, excluded by Git.
- First 8-image run missed positives (15.38% recall@5). Used as development data only. Added CLIP frame/crop agreement and provisional floor. Development recall@5 84.62%, 0/11 negative queries returned results. Separate 6-image public test, 24 queries, recall@5 84.62%, false positives 1/11. Details in tmp/v3valid.log and tmp/v3finaleval.log. Not sufficient for production calibration.
- First render passed desktop/mobile/overlay/empty checks. Tightening treatment of small boxes after visual review. Next regression rerun, artifact inspection, integrity checks, report, scan, commit and push.

## 05 · Release checks
- 32/32 Python tests (11 new), TypeScript, build, 5 calendar tests, intent, mock transport, verify, assistant, landmark and browser render checks passed. Local renders/Phase1-{Desktop,Mobile,Regions,Empty}.png inspected. Overlay labels now stay on one line. Small boxes downgraded to review.
- 100 record sidecar keys matched. SHA-256 inventory 301/301 identical and live database integrity ok. Cold import 3.084 s, first assistant visual query 1.948 s, warm medians 0.489–0.527 s across 3 prompts. English/Hindi/Kannada worker initialized.
- Original writes now use no-clobber same-volume links after complete temporary writes. Check tmp/v3-atomic.log, tmp/v3-replay.log and tmp/v3final.txt for post-change verification. Pending documentation, staged audit and branch publication.

## 06 · Verified release candidate
- Post-change bulk restart and duplicate checks passed with 30/30 signs and 90.91 s total. All 32 tests passed again. Final three original browser suites and the separate UI render suite exited successfully. See tmp/v3final.txt. The assistant endpoint returned 12 primary car results from 100 records with cloud disabled on the disposable preview at 127.0.0.1:8798.
- Replayed the 48 labelled queries and the mandatory assistant prompts. Held-out rankings unchanged. Results and limitations in docs/PHASE1.md. README includes setup. Desktop, mobile, region and empty-state PNGs are local only.
- Remaining external work: obtain representative field ground truth, improve false returns and recall, validate native-language OCR and profile GPU/total process memory. No live provider checks.
- Release handoff: check git status, staged secret scan and branch tracking. The release commit containing this entry is the checkpoint. If origin/feature/v3-multimodal-ai already equals HEAD, publication is complete. Do not repeat benchmarks or merge main.
