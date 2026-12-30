# Verification of the audit hardening changes

Verified locally on 2026-12-30 against the original `7c5b35d` baseline.

| Check | Observed result |
| --- | --- |
| Backend hardening suite | 21/21 passed, including OIDC signature/claims/scopes, stale edits, validation, query constraints, queue bounds/recovery, backup/restore and a frozen date boundary |
| Calendar transport suite | 5/5 passed with offline injected fetch: stable IDs, retry conflicts, durations, all-day boundaries and remote failures |
| Generated assistant scenarios | 13,500/13,500 passed across 4,629 unique normalized prompts; photo ranking remains stubbed |
| Existing test_seven.py | Passed with an explicitly selected disposable 100-photo baseline and mocked external calls |
| Existing check_assistant.py | Passed, including registered clients and mocked calendar data |
| TypeScript | npm run typecheck passed |
| Frontend | npm run build passed; compiled output written on D: |
| Asset preservation | All 114 original photo/model files match baseline SHA-256 values; 100 photographs retained |
| CI-style tests without ONNX weights | 19 passed; 2 model-dependent tests explicitly skipped |

The D: canonical source and original workspace mirror were byte-compared before
verification. The existing installed dependency cache in the mirror was used to
avoid slow D: package lookup. Test artifacts, isolated data and build output were
directed to D:. Python checks used installed Python 3.11; frontend checks used
Node 22.20.0. Clean setup/CI specifies Node 24 for Android tooling. A complete
clean installation of every pinned Python package was not performed.

Backend unit tests use isolated in-memory SQLite and disposable disk staging.
The backup/restore fixture additionally checks an actual copied SQLite file and
rejects changed file checksums. This does not establish cross-process job
recovery, production throughput, or preservation of an owner's live CRM database.
No live owner database was supplied. Synthetic test fixtures are never presented
as real clients, observations, training data, or an independent accuracy dataset.

No paid API calls, live Google changes, model downloads, or public deployment
were performed. Browser rendering, screen-reader behavior, Android hardware,
live identity-provider integration and real calendar recovery remain unverified.
The CI workflow has been added; its remote result is separate from local checks.

The generated pass count is not general NLP accuracy. No new blind photographic
evaluation, calibrated acceptance threshold or spatial-reasoning accuracy is
claimed. IMPLEMENTATION_STATUS.md and EVALUATION.md list remaining gates.
