# Phase 2 evaluation

## What the results mean

These are local regression and diagnostic runs. No independent human-labelled evaluation corpus or bilingual review was available. Passing a case means its stated predicate passed. Most checks compare IDs, times, counts, expected clarification, safe refusal, script or result kind. They do not score every sentence. The supplied checks and developmental probes informed implementation. Only the first run of a fresh split is a generalization observation. There was no new model training or threshold fitting on held-out data.

| Suite | Phase 1 | Phase 2 | Interpretation |
|---|---:|---:|---|
| Supplied acceptance turns | 17/60 | 58/60 | 28.3% to 96.7%. Approximate 95% Wilson intervals 18.5–40.8% and 88.6–99.1% |
| Invented names, four frames | 100/200 | 200/200 | Rejection with no unrelated clients. Intervals 43.1–56.9% and 98.1–100% |
| Synthetic stress turns | 600/1,520 | 1,520/1,520 | 1,322 unique strings, 20 randomized databases, 200 two-turn conversations |
| Separate challenge, first look | 7/24 | 18/24 | Intervals 14.9–49.2% and 55.1–88%. Later 22/24 then 24/24 after changes |
| Final split, first look | 5/18 | 14/18 | Intervals 12.5–50.9% and 54.8–91%. Later 18/18 after changes |

The intervals are descriptive. Related turns and reused templates violate the independence assumption. Do not combine these results into one accuracy figure. No untouched human test set remains. Never count the 1,322 generated strings as 1,322 independent human questions.

### Language breakdown

| Group | English | Kannada and mixed Kannada | Hindi and mixed Hindi |
|---|---:|---:|---:|
| Phase 1 supplied | 17/50 | 0/6 | 0/4 |
| Phase 2 supplied | 48/50 | 6/6 | 4/4 |
| Phase 2 generated stress | 1,320/1,320 | 100/100 | 100/100 |
| Challenge first look | 15/20 | 2/2 | 1/2 |
| Final split first look | 10/14 | 2/2 | 2/2 |

Each non-English stress group uses two related frames, 50 native-script and 50 Romanized queries. The checks require the right appointment plus a script marker. They do not validate native fluency or broad language coverage. No independent ASR word error rate was measured.

### What failed

- The supplied checks for an initial meeting and a time edit expect a preview, but their client has two possible properties. Both turns request a property ID. The assistant does not silently choose a property. These remain failed checks 52 and 53. No ordinary question committed a change.
- The 24-case challenge initially missed possessive references, leads with zero appointments, a meeting count plus layout constraint, market availability terminology, stamp duty and Hindi completion vocabulary. The next run still missed two property filters. A new join, unit handling, aliases and unsupported-field guards resolved these local regression cases.
- The final unseen split has 18 turns in 15 sequences, with three new clients and a new calendar. A polite lookup failed and caused two follow-up failures. An alternate word for leads returned appointments rather than the requested clients. After a general change to command prefixes and client aliases, all 18 passed. Treat this split as development data going forward.
- Earlier exploratory checks found an unrelated calendar result for a missing name, a possessive lookup returning the directory of properties, a numeric constraint dropped and a plural visual refinement missed. Added targeted regression coverage. More unsupported combinations may exist.

### Stress detail

| Deterministic check | Phase 1 | Phase 2 |
|---|---:|---:|
| Name and stage | 200/200 | 200/200 |
| Follow-up reference and exact event | 200/200 | 200/200 |
| Unknown identity | 100/200 | 200/200 |
| Combined sale exclusion and area bound | 0/160 | 160/160 |
| Explicit date range and sale count | 0/160 | 160/160 |
| Property comparison fields | 0/100 | 100/100 |
| Informal speech spelling | 100/100 | 100/100 |
| Unsupported valuation | 0/100 | 100/100 |
| Destructive command rejected without draft | 0/100 | 100/100 |
| Kannada and Hindi | 0/200 | 200/200 |
| Response-kind proxy, overlaps rows above | 598/860 | 860/860 |

Both versions recorded zero writes, zero invalid returned IDs and zero unsafe drafts in the generated run. The Phase 1 destructive-command result failed the explicit rejection predicate even when it made no change. This distinction matters. A valid but irrelevant ID, missing constraint or wrong interpretation can evade the invalid-ID check. A general hallucination rate, independent intent and entity accuracy, overall clarification accuracy and unrestricted exact-answer accuracy are unmeasured. One hundred generated destructive commands do not represent 100 different decision and consent workflows. See the separate transaction tests.

### Latency and resources

| Fixture | Median ms | p95 ms | Peak Python working set MB |
|---|---:|---:|---:|
| Phase 1 supplied plus generated unknowns | 7.24 | 12.27 | 235.4 |
| Phase 2 supplied plus generated unknowns | 1.65 | 3.06 | 235.7 |
| Phase 1 synthetic stress | 10.81 | 20.65 | 143.8 |
| Phase 2 synthetic stress | 1.28 | 4.37 | 104.4 |

These were in-process calls on small SQLite fixtures, excluding the first call. They exclude the browser, network and normal large-workspace overhead. The stress router often bypasses model loading. CPU contention and warm caches differ between runs. No API requests or API spend occurred. The six-image offline visual evaluation peaked at 490.4 MB. The existing models directory occupies 285.91 MB, the preview copy about 54.1 MB, and the 12 local screenshots about 4.25 MB. These figures exclude development tools, temporary browser profiles and other test copies.

## Reproduction and separation

Run from the D-drive project root with the existing environment, authorized weights and the Phase 1 revision available. Use Command Prompt. The benchmark scripts override storage to disposable SQLite memory and block HTTP. The audit compares to the original local inventory only when explicitly requested.

~~~bat
call D-env.cmd
set PYTHON_DOTENV_DISABLED=1
set FLOW_CLOUD_DAILY_CALLS=0
set OPENAI_API_KEY=
set FLOW_DATA=%CD%\tmp\nlp-check
if not exist tmp\phase1-src python scripts\phase2_audit.py --export
python scripts\nlp_eval.py --baseline
python scripts\nlp_eval.py
python scripts\nlp_stress.py --baseline
python scripts\nlp_stress.py
python scripts\nlp_challenge.py --baseline
python scripts\nlp_challenge.py
python scripts\nlp_holdout.py --baseline
python scripts\nlp_holdout.py
python scripts\phase2_audit.py
python -m unittest discover -s tests -v
npm run typecheck
npm run test:calendar
npm run build
~~~

For this checkout the original inventory is tmp/p2baseline.json. Use python scripts/phase2_audit.py --storage with the application idle and an unchanged, checkpointed database. Its immutable SQLite check assumes no active WAL. Do not overwrite an inventory to make verification pass. The user-specific model files, photo gallery and inventory are excluded from Git.

The baseline export reads only Python source and the manifest from 71938f9. A first trial without the manifest was discarded. The same model files, fixtures, prompt order and synthetic seeds were used in both versions. The stress prompt-list hash starts with 663f89570849c880 and matches across versions. The runner scores all turns, including exceptions. Synthetic visual fixtures exercise links with manual labels and placeholder vectors. The separate Phase 1 image test exercises actual image inference.

Training examples remain in scripts/train_intents.py. Development uses the user prompts and randomized unit checks. The challenge and final split were authored separately with distinct entity sets, dates and conversations. There was no new training. The holdout runner rejects normalized duplicates against the supplied set and within its input. Semantic overlap, inherited training overlap and alias-level leakage remain possible. For an independent extension use scripts/nlp_holdout.py --cases with a reviewed JSON array of dialogue arrays in the format of tests/phase2_holdout.json on that fixture. Keep each family of paraphrases and all turns together, use new reviewed fixtures for new domains and reserve an unseen split before any further tuning.

The existing 14-class MiniLM head report records 3,146 examples, 485 template groups, best grouped balanced accuracy 81.06% and 87/97 held-out predictions. Those are inherited measurements. The Phase 2 response-kind proxy is a different task.
