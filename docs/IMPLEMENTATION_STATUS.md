# Audit implementation and verification

This file tracks actual implementation, not a claim that every research or
deployment goal has been achieved. The original seven-part audit remains the
baseline. Live API access, independent photographic ground truth, a production
identity provider, and Android hardware are external verification dependencies.

| Requirement | Implementation | Verification gate |
| --- | --- | --- |
| Preserve photographs/models | D: working copy; SHA-256 baseline under D:/FlowFiles-Backups/before-hardening | Compare hashes after work |
| Preserve existing CRM | No live database was included in this checkout; existing databases no longer receive automatic fictional records | Disposable integrity and migration tests; actual owner database still needs backup/restore rehearsal |
| D: workspace | D:/FlowFiles-Merged is the canonical working copy; C: copy is retained for recovery | Paths and checksums |
| Mutation validation | contracts.py validates shapes, dates, IDs and references | tests/test_hardening.py |
| Concurrent editors | Revisions and 409 responses; SQLite immediate transaction for CRM changes | Stale editor and atomic failure tests |
| Authentication | Loopback demo restriction; production OIDC JWT verification with read/write scopes | Local rejection tests; real identity-provider deployment is not verified |
| Demo migrations | Import no longer remaps existing parcels or injects demo clients | Existing-state preservation test |
| Compound query semantics | Typed bounded plans; supported exclusions/unions, site comparisons, contacts, anti-join; unsupported constraints clarify | Independent regression cases |
| Calendar reasoning | Missing/invalid draft details clarify; compound status retains past/next meaning | Frozen-date and boundary tests |
| Grounding | Legal ownership is explicitly unavailable; response IDs remain verified | No ownership inference test |
| Visual honesty | Nearest results carry evidence channels, index version, accepted=false and relationshipVerified=false | No probability/confirmed-match claims |
| Calibrated visual acceptance | Not enabled: independent positive/absent-feature labels are unavailable | Collect authorized blind labels before setting a threshold |
| Grounded spatial relationships | Detector boxes retained; no new relationship-accuracy claim | Independent relationship labels required |
| Optional model replacements | Existing models retained; candidate protocol in docs/EVALUATION.md | SigLIP/Florence/ASR are not downloaded or enabled without measured evidence |
| Batch invariance | Sentence encoding uses identical per-query inference | Batch invariance regression; retraining metrics must be regenerated honestly |
| Optional models | ONNX sessions load lazily; typed CRM can start without weights | Missing-weight startup test |
| Durable uploads | Bounded SQLite queue, disk staging, restart recovery and retry endpoint | Queue tests; shutdown recovery rehearsal |
| Calendar sync | Local-first durable outbox; stable remote IDs; reconnect retries | Mocked contract tests; live Google remains unverified |
| Privacy/cloud limits | Cloud disabled without explicit daily cap; request concurrency and persistent attempt accounting | Mocked budget tests; exact currency billing is not predicted |
| Accessibility | Modal focus management, inert background, aria-modal/status; voice defaults off | Automated browser and manual screen-reader gates |
| UI identity | Existing palette retained | Build and responsive visual review |
| Packaging | Preflight, backup/restore, typecheck, benchmark commands and CI | Run commands and record results below |
| Full query-language coverage | Partial: supported constrained operations execute; unsupported combinations/date ranges clarify | Broader joins, ranges and plural referents remain future work |
| Name-correction suggestions | Existing conservative resolver retained | Uniform suggestion/confirmation UX is not implemented |
| Architecture refactoring | Contracts, query planning, jobs, clock, access, budgets and calendar transport extracted | JSON CRM storage and the large main UI component remain |
| Historical reporting | Existing append-only history retained | Full historical state reconstruction/reporting is not implemented |
| Results-panel redesign | Existing map/modal workflow retained; evidence labels and focus behavior improved | Persistent results panel, token consolidation and rendered UX review remain |
| Performance gates | Benchmark utility supplied; lazy loading and bounded jobs implemented | New production workload thresholds have not been measured/passed |
| Generalization/accuracy | Existing development tests remain scoped; no invented independent dataset | Blind evaluation not yet available |
| Public production release | Not performed | Identity, authorization, operations, privacy and restore review required |

## Measured verification

Results are recorded after execution in docs/VERIFICATION.md. A target is not a
passing result. Existing generated scenarios are regression coverage, not an
estimate of real-world accuracy. No paid calls are made by the test suite.
