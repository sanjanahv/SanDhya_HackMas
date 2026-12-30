# FlowFiles Real Estate V3.0 · Phase 2

The assistant now resolves people, dates, property comparisons and follow-ups on current records. A separate preview and decision flow can create and reschedule local meetings. The build is suitable for a supervised demonstration. Free-form multilingual use and unattended operations still need evaluation.

The source branch is feature/v3-conversational-intelligence. Its parent is Phase 1 at 71938f9, which contains the merged V2 baseline. No merge to main is part of this release. See the [architecture](NLP_ARCHITECTURE.md), [measurements and failure analysis](NLP_BENCHMARKS.md) and [checkpoint log](../PHASE2_PROGRESS.md).

## What changed

| Area | Phase 1 | Phase 2 |
|---|---|---|
| Read path | Local embeddings, intent head and specialist handlers | Adds scoped identity, civil-time parsing, typed status predicates and cross-record operations |
| Memory | Browser supplied references | Adds server-side session IDs and revisions, pending clarifications, ordered selections and expiry |
| Evidence | Linked cards and photo evidence | Adds source and revision details, aggregate source notes and separate comparison fields |
| Meetings | Draft opens an editor | Adds bounded local proposals, conflict checks, explicit decisions, rollback and verified persistence |
| Optional API | Read-only tools with daily attempt gate | Adds token monitoring, source-safe presentation choices, masking and budget/service indicators |

### Source map

- New backend components include dialogue.py, nlp_entities.py, nlp_time.py, nlp_reports.py and meeting_plans.py. Integration changes touch server.py, security.py, questions.py, assistant_engine.py, visual_search.py, cloud_budget.py and openai_tools.py.
- The existing identity and visual palette remain in main.tsx, Answer.tsx, AssistantSettings.tsx and Map.tsx. Conversation.tsx and conversation.css contain the history, controls and evidence view.
- language.py delegates offline training to scripts/train_intents.py. demo_seed.py and demo_seed.json isolate starter identity data from store.py and relationships.py. listing_footer.py stops creating sample capture dates and assigning a location by listing ID.
- New evaluation tooling includes scripts/nlp_eval.py, nlp_stress.py, nlp_challenge.py, nlp_holdout.py, phase2_audit.py and phase2_render.mjs. Fixtures and assertions live in tests/phase2_prompts.json, phase2_holdout.json, test_cloud_controls.py and test_conversation.py. The README, progress file and three Phase 2 guides record usage and recovery.

### Model selection and limits

The existing CPU setup was retained on a Ryzen 5 5500U with 12 logical processors and about 16.46 GB visible RAM. The local quantized [MiniLM-L6 encoder](https://huggingface.co/Xenova/all-MiniLM-L6-v2) and 14-class head remain the semantic fallback. The [upstream model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) lists Apache 2.0. Exact local conversion provenance remains incomplete. The previous model assets are integrity checked. CLIP, DETR, local OCR and voice assets remain in place.

No new checkpoint was downloaded, trained or fine-tuned. A larger multilingual sentence encoder was considered but was not benchmarked or selected. No independent multilingual labels were available to establish an improvement. Only the current stack and its upgraded local orchestration were measured. Language detection, script handling, phonetic keys, normalization and localized answer templates are limited. General translation, multilingual semantic parity and Phase 3 speech quality remain open.

## Completion assessment

The ratings below address implemented capability and verification separately from prompt accuracy.

| Requirement | Status | Evidence and remaining boundary |
|---|---|---|
| Complex multi-condition questions | Partially implemented | Nested status algebra, area ranking, joins, activity and date filters. Arbitrary nested joins, exclusions and numeric groupings remain limited. |
| Conversational memory | Implemented but partially verified | Thread isolation, scalar and list follow-ups, revision checks, expiry and reset tested. Some subject changes, previous filters and ambiguous references still require restating. |
| Spelling and speech correction | Partially implemented | Spoken digits, fillers, edits and phonetic matching. Real noisy speech and location variation lack broad testing. |
| Unknown-client detection | Implemented but partially verified | Unknown name probes, possessives and near matches. Unrecognized syntax can still evade the name parser. |
| Intelligent name suggestions | Implemented but partially verified | Exact, variant, suggestion, duplicate and absent paths. Transliteration collisions and rare names need independent review. |
| Clarification | Implemented but partially verified | Clickable options, pronoun safeguards, continued meeting slots and time edits. Some unsupported questions need a complete restatement. |
| Historical and temporal reasoning | Implemented but partially verified | Controlled clock, leap dates, year boundaries, report periods and retained events. Missing transaction dates and incomplete event history constrain totals. |
| Property comparisons | Implemented but partially verified | Two to six sites, recorded fields, interest, meeting counts, linked photos and map targets. No verified price or road-quality data. The copied gallery has no parcel associations. |
| Multilingual intelligence | Partially implemented | Kannada, Hindi, Romanized, mixed and English support for common reads. No independent native validation or general multilingual model evaluation. |
| Multi-step execution | Partially implemented | Confirmed local creation, limited batches and one reschedule. No autonomous Google updates, message sending, destructive changes or general undo. |
| Hallucination prevention | Implemented but partially verified | Linked ID checks, bounded execution, support records, fail-closed cases and uncertainty. Aggregate provenance is incomplete. A missed constraint can still yield a wrong answer. |
| Controlled OpenAI integration | Implemented but partially verified | Strict proposals, local checks, opt-in and quotas verified with mocks only. Real service, credit availability, generation quality and billing are untested. |

## Verified workflows

- A synthetic leap-day sale returned the recorded buyer, parcel and timestamp. The next meeting and the last completed meeting were separate lookups. A photo query followed by selection of the first property and its interested client led to that client's next appointment in the linked test fixture.
- In Chrome a combined property exclusion and area threshold returned 13 results on the preview copy. Comparing the first two showed 377.15 and 372.00 m². The larger-property follow-up retained that pair. Clearing the conversation made a subsequent comparison require a selection.
- The browser proposed a spelling correction, required selection, and then showed a verified profile. A fabricated client produced no profile. A Kannada status question and Hindi meeting question returned localized summaries.
- Browser edit followed by cancel left the schedule unchanged. Confirming a new proposal saved one meeting on a separate copy. Tests exercised duplicate confirmations, stale records, expiry, conflict rollback and rescheduling. No actual messages or external calendar writes were attempted.
- A current-record test created 30 fresh synthetic names and IDs, varied the wording and sale date, and repeated the identical question before and after a committed SQLite record change. All 30 shifted from enquiry to confirmation and showed the sold status and correct date window without retraining or source changes.

## Preservation and shortcut audit

The original project was left untouched. All 301 top-level storage file hashes matched the pre-work inventory. All 100 original photo content hashes matched. SQLite integrity was OK, with 52 clients, 96 sites and 62 meetings. All five manifest-listed weights passed SHA-256 checks. The 100 gallery photographs are independent references without verified CRM parcel links. No associations were invented.

The reviewed runtime had demo names, two sample map targets, static profile text, offline example templates mixed into the encoder module and a listing export that generated a date and selected a region by ID. These were isolated or removed. The follow-up scan found no supplied question strings, demo full names, literal BDA property IDs or ISO dates across 45 root source candidates. No test-specific question-to-answer lookup was identified. The scan is heuristic. Legacy geography rules, domain verbs, fixed business statuses, response formats, synthetic seed data and offline training or test examples still exist. Serving code obtains CRM facts from the active records.

A branch-wide review excluded raw customer data, keys, environment files, screenshots, private documents, caches, database copies and model weights. Local usage settings were unchanged. No paid API requests were made.

## Browser and regression evidence

All 46 Python unit tests and five calendar cases passed. Existing test_seven, check_assistant, test_intents, verify and landmark_test finished successfully. The intent regression reported 698 checks and no failures. TypeScript and the Vite build passed, with a bundle-size warning. Three existing browser suites passed including voice playback, camera, local CRUD, calendar, map, reduced motion, autocomplete and widths down to 320 pixels. The separate Phase 2 browser run verified keyboard focus and Escape, 390-pixel comparison, source controls, context reset, the meeting decision lifecycle and a photo follow-up. A full screen-reader and WCAG audit remains open.

The restart test recovered 30 of 30 synthetic uploads and read all 30 signs. The six-image visual test retained 11/13 recall at five and one false positive on 11 negative queries. These small tests do not establish accuracy in an unfamiliar gallery.

The loopback preview uses a separate copy of the disposable gallery. This session used http://127.0.0.1:8802 with cloud and Google credentials disabled. It is available while the local process runs. Run node scripts/phase2_render.mjs with an authorized disposable tmp/v3gallery copy, built frontend and Chrome for screenshots. It uses another copy and port 8803. The local renders directory holds Phase2-Filters, History, Unknown, Suggestion, Compare, Mobile, Kannada, Hindi, Preview, Sales, Visual and Sources PNGs. Screenshots remain local.

## Project assessment

Subjective engineering assessment out of ten, without independent judging or a competitor survey.

| Dimension | Score | Basis |
|---|---:|---|
| Innovation | 8 | Conversational CRM and photographic evidence in one workspace |
| Novelty | 7 | A distinctive workflow assembled from established components |
| Technical depth | 8 | Local models, record joins, transaction checks, UI and reproducible probes |
| AI sophistication | 7 | Grounded hybrid routing, with limited multilingual generalization |
| NLP robustness | 6 | Clear gains and visible misses on unfamiliar syntax |
| UI and UX | 8 | Integrated evidence, mobile comparison and action review |
| Application readiness | 6 | Single-process memory, incomplete historical data and external integrations unverified |
| OpenAI showcase potential | 7 | Strong local demonstration and guarded tool use, without live API evidence |

Priority follow-up work is an independently labelled multilingual evaluation, broader compositional and follow-up tests, explicit historical sale data, authorized parcel links, production authentication and concurrency tests and a complete accessibility review.
