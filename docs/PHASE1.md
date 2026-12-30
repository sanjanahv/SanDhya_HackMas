# FlowFiles V3.0 · Phase 1 implementation and evaluation

30 December 2026 · feature/v3-multimodal-ai · parent 5f59987

## Release decision

Suitable for a supervised offline demonstration. Keep independent calibration open. On a small held-out set the new primary list rejected ten of eleven impossible queries but lost two positive queries that V2 retrieved in its first five. Review suggestions and inspect regions before acting. No determination of title, dimensions, address, price, activity or physical depth can be made from these predictions.

## Design and model selection

V2 ranked by semantic similarity across a frame and four crops, assisted by learned tags and notes. It could return neighbours even for an absent object. V3 keeps the original implementation for comparison and adds these stages.

1. The single-worker durable queue validates the image, normalizes EXIF orientation and indexes the original before any footer. An exclusive same-volume file link publishes the completed original without replacing a pre-existing file. Jobs survive a process restart. Progress stages are transient and final status is persisted. Use one server worker.
2. Quantized CLIP, DETR, the existing attribute heads and sentence encoder remain local. The image features include a version and timestamp, central pixel samples for DETR regions, possible environment and landmark labels from contrastive prompts, and optional OCR. The generated summaries are constrained templates. Relative image bands are supported. Foreground versus background depth, ownership, actions and real distances are unknown. Pixel samples can include surroundings. Some scene hints are wrong. Short noisy OCR strings are filtered in the UI.
3. The search plan represents AND groups, alternatives, negations and selected spatial clauses. It handles selected speech variants, typos, fuzzy OCR and prior-result IDs. It applies the original property filters before searching. Candidate order uses evidence tiers, conflicts, supported clauses, region area, weakest semantic clause and mean. A provisional .18 scene similarity floor and top frame/multi-view agreement admit semantic suggestions. The floor was selected after examining the eight development images. It is model-specific and uncalibrated. Small regions below 2% of area stay tentative. Strong evidence requires direct detector support without unresolved clauses. A detector can still make mistakes. Unmatched neighbours remain available separately. The low-level search endpoint includes labelled neighbours for compatibility. Use the assistant response for primary versus optional lists.
4. Region geometry compares edges and gaps for left, right, above, below, beside, near, containment, outside and horizontal between. Near uses a box-size heuristic. Interaction and depth clauses remain unverified. A non-detection cannot establish absence. Complex nested alternatives, mixed negation scopes and long conversations remain limited. The vector scan is exact and linear in gallery size. No large-gallery throughput claim is made.
5. The existing OpenAI opt-in and daily cap remain intact. No live AI requests, new hosted service, or new model training. The optional review still operates over local candidates. The original map, CRM, OIDC and calendar remain in place.

The installed ONNX models and the original ranking were measured. Tesseract.js 7 with pinned language data was added as a bounded subprocess with a 25 s timeout, local traineddata hashes and no CDN fallback. English is the default. The optional Kannada and Hindi language packs loaded in a combined worker. Native-script accuracy was not measured. The [OCR engine](https://github.com/naptha/tesseract.js) is Apache-2.0. npm reports MIT for the data wrappers. Retain upstream [traineddata notices](https://github.com/tesseract-ocr/tessdata_fast/blob/main/LICENSE) when redistributing assets.

SigLIP/OpenCLIP replacements, Florence-2 and Grounding DINO were considered but not downloaded or benchmarked. With 2.80 GB available RAM, a working local baseline, and no large labelled property corpus, no replacement demonstrated a gain. Weight-specific license and deployment review are outstanding before adopting those alternatives. No GPU acceleration was enabled. Existing weights and private data are excluded from Git.

## Reproduce on Windows

Use the existing README environment and authorized local model assets on D. From Command Prompt in the project root, activate D-only paths before installing packages. Do not run live migrations during testing. These commands assume an installed Python 3.11 project environment and Node 24.

```bat
call D-env.cmd
set PYTHON_DOTENV_DISABLED=1
set FLOW_CLOUD_DAILY_CALLS=0
set FLOW_MODE=demo
set FLOW_DATA=%CD%\tmp\v3qa
npm ci --prefix ocr --ignore-scripts --no-audit --no-fund
npm run typecheck
npm run test:calendar
npm run build
python -m unittest discover -s tests -v
python scripts/phase1_bulk.py
```

Set FLOW_OCR_LANGS to eng,hin,kan for local multilingual inference or off to skip it. Missing Node or language assets leave OCR unavailable. CLIP image and detector weights are required for full indexing. FLOW_VISUAL_V3=0 restores the original ranker. The new metadata remains readable. Credentials are unnecessary for local analysis. Use a fresh environment for a normal launch.

For legacy media, stop writers and copy the entire storage directory to an unused tmp/v3gallery directory. Never use the live directory as the reindex target. Verify originals and preserve the backup. Run:

```bat
python scripts/reindex_photos.py tmp/v3gallery
node scripts/phase1_render.mjs
python scripts/reindex_photos.py tmp/v3gallery --publish-features
```

The first command commits one photo per transaction, checks original hashes and skips current features. The second launches a temporary server on 8798. Stop any previous preview on that port first. The third publishes a local, ignored visual-index/features.json only after a successful pass. Restart the standard server to load it. This sidecar contains observations keyed by original hash, including potentially private text. Protect it like storage. It does not replace live vectors or CRM records. Do not use a sidecar to change incompatible embedding families. Keep a separate database copy for that migration. New uploads persist features inside photo metadata. A local filesystem supporting hard links is required. All screenshots, temporary databases and browser profiles remain local.

## Evaluation protocol

The target is 500 independent images and 1,000 human queries. This pilot has **14 distinct images and 48 labelled queries**, plus follow-up probes and synthetic engineering checks. It cannot support a production accuracy claim. The original 100 images were used for reindex and UI verification only. No upgrade training used them.

The eight development images comprise four visually reviewed, previously held-out local plot fixtures and four public sample images. Their listing references did not overlap the road-head training groups or demo manifest. Development images informed the semantic gate. The separate six public test images were reviewed before running inference. They cover textures, a launch scene, a clock and coins, not a representative real estate collection. No labels were generated by the recognition models. The split guard compares SHA-256 and 64-bit difference hashes across supplied splits, rejecting cross-split distances of five bits or less. This is not a guarantee against every transformed duplicate or unknown overlap with model pretraining.

Obtain the public samples from the scikit-image 0.25.2 wheel without installing it. Use the [dataset documentation and credits](https://scikit-image.org/docs/stable/api/skimage.data.html). Copy the ten named public files from skimage/data into tmp/v3fixtures. The local validation images must already be authorized in tmp/plots. No image is committed. Use scripts/phase1_cases.json to identify the filenames. Use another manifest for a new benchmark. Each train, validation or test entry contains an images dictionary of IDs to relative paths and queries as pairs of text and relevant ID arrays. An empty array means impossible. Optional objects, ocr and spatial entries give independent checks. The bundled manifest resolves paths under tmp/v3fixtures. Custom manifests resolve paths beside the file.

```bat
python -m pip download --only-binary=:all: --no-deps scikit-image==0.25.2 -d tmp/v3fixtures
python scripts/phase1_eval.py scripts/phase1_cases.json --split validation
python scripts/phase1_eval.py scripts/phase1_cases.json --split test
```

The script creates a new disposable database for each split. Each ranker uses the same embeddings, no landmark notes and the same gallery. V2 is the retained original scoring path. V3 counts both strong and possible primary results. Optional neighbours do not count. V2 returned unconfirmed neighbours, so its 100% false-return rate measures list presence, not a false claim of certainty. Recall@K is the mean fraction of relevant items recovered per positive query. Precision@5 divides hits by five even for short lists. MRR uses the first relevant item. False positives measure any returned primary result on negative queries. Each split has 13 positive and 11 negative queries.

| Metric | Development V2 | Development V3 | Held-out V2 | Held-out V3 |
|---|---:|---:|---:|---:|
| Recall@1 | 80.77% | 80.77% | 88.46% | 80.77% |
| Recall@5 | 96.15% | 84.62% | 100% | 84.62% |
| Precision@5 | 20.00% | 18.46% | 21.54% | 18.46% |
| MRR | .9103 | .8462 | .9615 | .8462 |
| False-return rate | 100% | 0% | 100% | 9.09% |
| Correct no-match on negatives | 0% | 100% | 0% | 90.91% |
| Match/no-match decision accuracy | 54.17% | 95.83% | 54.17% | 87.50% |
| First rank call after clearing text caches | 251 ms | 258 ms | 170 ms | 180 ms |
| Repeated rank median | 31.7 ms | 31.6 ms | 18.3 ms | 22.2 ms |

On development probes, object presence decisions matched 8/8 labels including three negatives, 2/3 geometric checks agreed, and OCR read 1/2 expected substrings on a photographed plan. These are tiny checks, not mAP, action recognition, or character error rates. No equivalent labels were available for the held-out images. The final test missed a compound tower/rocket question and blue sky. A red balloon query returned a false suggestion. The 90% recall and below 5% false-return targets remain unmet. Replay after small-box changes preserved the held-out rankings and metrics.

## Acceptance evidence

All 15 requested prompts were exercised through the assistant. The unspecified absent object was instantiated as a submarine. A cat search was inserted as a positive anchor before the three follow-ups. The numbers below are returned primary counts, not accuracy. The gallery is unlabelled. Development cases 1–12 have eleven negatives and one relevant coconut-tree scene. No positive child/balloon or depth benchmark was available.

| Prompt | Development | Existing 100 |
|---|---:|---:|
| Child holding balloon | 0 | 0 |
| Red scooter beside tree | 0 | 0 |
| Blue water tank | 0 | 1 |
| Opposite unfinished building | 0 | 1 |
| Coconut trees without visible vehicles | 1 | 6 |
| Yellow excavator | 0 | 1 |
| Shop signboard | 0 | 1 |
| Red soil and white car | 0 | 0 |
| Black gate left | 0 | 0 |
| Construction materials near entrance | 0 | 0 |
| Purple helicopter | 0 | 0 |
| Absent object | 0 | 0 |
| Another similar photograph | 6 | 6 |
| Only paved roads | 2 | 0 |
| Exclude construction | 0 | 3 |

The scripted follow-up harness keeps the last nonempty set for these probes. The UI can clear context after an empty response. Two development paved-road suggestions were unsupported by the reviewed scenes. This remains a follow-up weakness. No positive match is claimed from an empty result. The isolated region tests use known synthetic geometry.

## Runtime and verification

- Ryzen 5 5500U, 12 logical processors, integrated Radeon, 16.46 GB RAM, 142.39 GB free on D at inspection. Existing model directory 285.91 MB. OCR dependencies 72.19 MB, language cache 6.26 MB, feature sidecar 108,122 bytes, web build 549,178 bytes. CPU inference only. Python peak working set reached 491.8 MB in the development evaluation. Node subprocess and GPU peaks were not instrumented.
- Reindexed 100 gallery copies in 281.09 s. The observation-only migration re-used the existing detections and vectors in 3.42 s. Independent indexing averaged 3.128 s and 3.309 s per image on development and test. No separate V2 indexing baseline was measured.
- Separate 100-photo backend measurement recorded import in 3.084 s and first complete assistant call in 1.948 s. Five warm calls each for three prompts gave medians of 0.489–0.527 s, maximum 0.808 s. The under-three-second target passed for these calls. Latency excludes browser/network and concurrent production workloads.
- Thirty generated signs were queued concurrently, interrupted during processing, recovered, and searched after a second restart. All 30 had exact expected English text. The post-write-safety rerun took 90.91 s including startup, replay and checks. This tests scheduling and clean text, not 30 independent field photos. Single camera and file uploads passed. Duplicate and corrupt input handling passed.
- TypeScript, Vite build, five calendar tests, 32 Python tests, 698 intent checks plus sale lifecycle, test_seven.py, check_assistant.py, verify.py and landmark_test.py ran. The latter is exploratory. The frontend build warned about the 501.69 kB JavaScript chunk. Browser smoke, workspace and assistant suites passed in Chrome with disposable profiles. The no-match and sequential edit expectations were updated for the new contract. Cloud and Google integrations used mocks, not paid services. No production identity provider or physical Android device was tested.
- Offline Chrome render checked real assistant response, text and voice routing in the smoke suite, expandable evidence, toggled boxes and the empty state. Storage SHA-256 inventory matched 301/301, SQLite integrity was ok and 100 sidecar IDs matched. The active demo is a disposable snapshot. Do not enter permanent CRM updates in it.

## Remaining work

Collect consented property photography and independent human labels for unseen layouts, camera viewpoints, lighting, signage scripts and true action/depth counterexamples. Separate by listing and capture session. Validate calibration and colour localization before enabling stronger claims. Check process-tree memory, high-volume indexing, physical mobile devices and live provider integrations separately. Accuracy and scalability beyond the tested samples are open.
