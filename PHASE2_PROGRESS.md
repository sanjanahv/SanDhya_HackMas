# Phase 2 progress

## 00 · Starting checkpoint
Clean checkout on feature/v3-multimodal-ai tracking origin. Phase 1 reports and integration reviewed in the current session. Pending remote verification, inventory, test fixtures, local query planner, conversations, action safety, UI, evidence, evaluation and publication.

Resume with git status and the most recent checkpoint. Preserve existing user work. Keep D-only paths via D-env.cmd. Use PYTHON_DOTENV_DISABLED=1, FLOW_CLOUD_DAILY_CALLS=0 and a fresh disposable FLOW_DATA under tmp. Never write to production storage during tests. Do not repeat completed benchmarks unless the code changes.

## 01 · Baseline and shortcut audit
- Verified local and origin Phase 1 at 71938f9. Created feature/v3-conversational-intelligence. Hash inventory tmp/p2baseline.json matched all 301 files. SQLite ok. Paid cloud gate off.
- Inspected the prior pipeline, tests and Phase 1 reports. Moved fictional seed names into demo_seed.json and offline templates into scripts/train_intents.py. Map.tsx now fits available geometry. Confirmed 52 demo clients and encoder inference. No question-keyed answer table found.
- scripts/nlp_eval.py and tests/phase2_prompts.json freeze the 60 supplied checks and 200 generated names. The first Phase 1 extraction lacked its weights manifest and was discarded. Verified baseline with manifest, zero exceptions, 17/60, 100/200 unknown rejection, zero writes. Results tmp/phase1-nlp.json. Next implement time, identity, dialogue, safe actions and UI.

## 02 · Grounded local dialogue and guarded actions
- Added nlp_entities.py, nlp_time.py, nlp_reports.py, dialogue.py and meeting_plans.py. Updated server, security and assistant_engine for conversation and decision endpoints, principal binding and clock control. Local meeting proposals expire, invalidate on change and require a single-use decision. No Google writes.
- tests/test_conversation.py passed 7 tests, including 30 random client / parcel / sale date replacements, direct before and after assertions, scope isolation, stale decisions, cancellation, edit, reschedule and replay. 32 existing unit checks, test_intents, check_assistant, landmark_test, verify and test_seven passed across runs after fixing empty calendar scope, split spoken digits, cloud agreement and range handling. Rerun full suite after final changes.
- Frozen checks 58/60, 200/200 invented names, zero writes. #52 and #53 intentionally ask which of two linked sites to use, so the expected previews fail. Do not change evaluation labels. Next implement budget controls and UI, broaden synthetic testing, preservation, documentation, render and publish.

## 03 · Conversation view and cost controls
- Conversation.tsx and conversation.css, main.tsx, Answer.tsx and AssistantSettings.tsx now support in-tab history, reset, sources, property comparison, suggestion chips and explicit local preview controls. Removed static demo identity and date from the profile. listing_footer.py no longer invents a date or selects a region by a fixed listing ID.
- cloud_budget.py, openai_tools.py and server.py preserve zero requests by default, meter attempts and reported tokens, stop at daily thresholds, mask phone/email in routing and report service state. tests/test_cloud_controls.py uses mocked HTTP only.
- 42 unit checks, all five legacy Python scripts, TypeScript, production build, five calendar checks, test_assistant_ui and test_workspace passed. Build warned about bundle size. Smoke, visual tests, rendered verification and benchmarks in progress. scripts/nlp_stress.py freezes 1,520 generated turns, including 200 two-turn sequences. Initial upgraded run passed all narrow assertions. These share templates and are not independent human labels. See tmp/phase2-stress.json. Next review baseline, hard cases and browser controls.

## 04 · Browser, recovery and cross-version measurements
- All three legacy Playwright suites passed, including audio, camera, map, CRUD and calendar changes on copies. Restart probe recovered 30/30 images and read 30/30 signs. Repeated the six-image Phase 1 test on the current pipeline. 11/13 recall at 5 and 1/11 negative false positives, matching the previous small visual test.
- Both generated stress runs used the same prompt digest (663f8957...). Phase 1 passed 600 of 1,520 narrow checks, Phase 2 passed 1,520. Neither wrote records or returned invalid IDs. Shared templates overstate generalization. Details under tmp/*-stress.json.
- Expanded guarded filtering, multi-name support, month parsing and missing fields. Hardened questions.py for non-BDA IDs. scripts/phase2_render.mjs first exposed a plural photo refinement bug. Fixed visual_search.py and dialogue.py, then passed 12 real screenshots including 390px comparison, keyboard, confirm, edit, cancel, history and visual refinement. No parcel links exist for the 100 copied gallery photos. No links were invented. Next perform additional challenge probes, final checks, documentation and push.
