# Geospatial checks and measured results

## Reproduction

From the repository root on D use the project virtual environment and a new private directory under tmp. Keep TEMP, TMP, PIP_CACHE_DIR, npm_config_cache, HF_HOME, PLAYWRIGHT_BROWSERS_PATH and model caches on D. Use FLOW_MODE=demo, PYTHON_DOTENV_DISABLED=1, FLOW_CLOUD_DAILY_CALLS=0, empty cloud keys and OPENBLAS_NUM_THREADS=1. Run large browser and model checks sequentially. Use an approved disposable copy with the expected private data for legacy and browser checks. Never run edits against live storage.

| Command | Scope |
| --- | --- |
| `python -m unittest discover -s tests -v` | Backend, access checks, conversation, visual, voice, calendar and GIS tests |
| `python scripts/geo_acceptance.py` | Isolated loopback HTTP server tests with generated original files. Visual extraction stubbed in this harness. |
| `python scripts/geo_eval.py` | Seeded synthetic spatial scale, analytical geometry and SQLite migrations |
| `python scripts/geo_audit.py` and `python scripts/phase2_audit.py --storage` | Private local source, image, weight and hash checks. The inventory must predate changes. |
| `npm run typecheck`, `npm run build`, `npm run test:calendar`, `node --test tests/voice_text.test.mjs` | TypeScript, Vite, calendar and voice controls |
| `node scripts/phase4_render.mjs` and `python scripts/geo_movie.py` | Windows Chrome, disposable tmp/v3gallery with local feature enrichment, loaded landmarks, build and port 8810. FLOW_LIVE_TILES=1 permits the first ordinary satellite view. Default blocks external loads. The video encoder uses the existing imageio-ffmpeg tool. |

## Spatial scale

Measured on the local Ryzen 5 5500U with 12 logical processors and constrained free memory. These are in-process search times, excluding network, speech, rendering and HTTP serialization. Seeded points on the equator permit an independent radius and rank oracle from the WGS84 semi-major axis and longitude angle. Each size had 25 different radii.

| Properties | Correct ordered sets | Precision / recall | Cold ms | Warm median ms | Warm p95 ms |
| ---:| ---:| ---:| ---:| ---:| ---:|
| 100 | 25/25 | 1 / 1 | 2.8 | 0.7 | 1.1 |
| 1,000 | 25/25 | 1 / 1 | 24.0 | 7.5 | 9.4 |
| 5,000 | 25/25 | 1 / 1 | 126.0 | 30.8 | 59.2 |
| 10,000 | 25/25 | 1 / 1 | 226.4 | 70.7 | 107.3 |

- One degree on the equator agreed with 111,319.49079 m to three decimal places. The equatorial one-degree square agreed with the reference 12,308,778,361.469 m² to one decimal place. The nearest-neighbour index agreed with exhaustive ellipsoid search for 100/100 global queries. The exhaustive comparison tests pruning and ordering, using the same distance library.
- Analytical L-shaped membership passed 1,000/1,000 and interior markers 100/100, with additional tests for holes, malformed shapes, duplicate vertices and self-intersections. We observed 25/25 successful isolated history installs, explicit associations and restores, zero inferred links and SQLite integrity OK. These measure logic on supplied evidence. There is no independent real-photo association denominator.
- Five generated uploads passed, including valid JPEG and HEIF GPS, missing PNG GPS, malformed hemisphere and conflicting camera/device fixes. Original bytes remained identical in 5/5. Separate unit fixtures covered PNG EXIF, signed rational and decimal coordinates, malformed ranges, negative coordinates and missing tags. No GPS was recoverable from any of the 100 legacy originals. All had a defensible estimate classification. No address, survey or photo accuracy percentage is inferred.
- Final desktop tool opening took 294 ms from click to first result. A browser state fixture with 1,000 synthetic pins opened in 341 ms with 81 groups visible after zoom. Earlier runs ranged from 336 to 418 ms. This checks grouping and responsiveness without 1,000 complex polygons. It does not measure sustained frame rate. Final evidence includes 25 successful imagery responses, 18 local screenshots and a silent 17.633-second recording. No live route latency measurement was possible.

## Acceptance coverage

| Requested checks | Evidence and caveats |
| --- | --- |
| 1–10 | geo_acceptance, test_geo_core and file hashes cover image formats, warnings, missing GPS, multiple photos, no links, correction and restoration. Genuine new field capture remains untested. |
| 11–20 | Core and evaluation tests plus real Chrome vertex drag, undo, redo, cancel, confirm and restore. Capture positions stay separate even when outside the selected polygon. Complex shapes use replacement import. |
| 21–30 | Dynamic radius, closest ranking, multiple amenities, sold exclusion, polygon and viewport filters, unknown names, pair distances and verified-only filtering. Positive independent evidence used a synthetic registry. |
| 31–40 | test_geo_search checks a ten-turn read-only sequence including layout, availability, nearest, photos, interested client, previous stop, visit, another property, distance restriction and reason. Replacing a coordinate, status or photo link changes the result. |
| 41–50 | Chrome location denial and tile blocking, mocked route timeout and expired HTTP response, local geocoding miss, stale and invalid changes, duplicate points, unsupported boundaries and hash preservation. No expired live key or live geocoder was exercised. |

Language probes include English, Kannada script, Hindi script, Romanized Kannada, Romanized Hindi and mixed language. Each had at least one successful controlled geographic query. These short grammar probes do not measure broad speech recognition. Phase 2 held-out text passed English 14/14, Kannada 2/2 and Hindi 2/2. The Phase 4 browser speech recognizer is simulated. Phase 3 separately exercised real local synthesis and recognition using synthetic audio.

## Regression record

The final backend suite passed 78/78. Calendar passed 9/9 and voice control tests passed 4/4. The production build and typecheck passed with a Vite large-chunk warning. The separate legacy intent test passed 698/698. test_seven, check_assistant, verify and landmark_test exited successfully. Visual validation and test both measured recall@5 of 0.8462, with decision accuracy 0.9583 and 0.875 respectively on small splits. Phase 2 frozen prompts passed 58/60, retaining the two baseline scheduling clarification misses at 52–53. Challenge passed 24/24 and holdout 18/18. The 1,520-turn stress run had 0 invalid IDs, errors, writes or unsafe drafts. All 200 generated unknown-client cases passed.

Voice clean text passed 40/40 scored business checks across 68 inputs. The mutation test passed 50 changed pairs, 50 unknowns, 100 narrations and three WAV comparisons. Chrome checks passed for assistant, workspace, mobile/desktop CRM, camera upload, actual image indexing, calendar CRUD, Phase 1 visual overlays, Phase 2 conversations, Phase 3 voice and Phase 4 tools. The Phase 3 browser run reported no playback overlap. These suites ran at their respective checkpoints. The latest Phase 4 browser run blocked external loads. It checked desktop and mobile use, measured and changed three search regions, preserved the status filter, reset a multi-leg measurement and confirmed that no area search changed the parcel revision. The earlier satellite view was retained. The circle area test compared the 360-segment geodesic approximation with a local analytical 1 km circle to within 0.01%. New language tests distinguish the viewport from the selected region and exercise empty results, changed statuses, moved reference pins and forgetting a device location.

The Phase 4 results above apply to this feature branch. An independent preflight on a disposable export of the later main at 66d777f passed the geographic upload exercise, build and 10 calendar JavaScript checks. The combined backend suite on that export passed 80 of 82 checks with the local model weights. An added calendar test invoked a router without the FastAPI middleware context, and the metrics check saw the one recorded error. No later-branch files were changed.

Initial failures included read-only map fields on CRM round trips, visual vocabulary and layout collisions, client-count context leakage, and a stale amenities panel. Corrections were retested. One upload indexing run failed and a parallel Chrome run exhausted memory. Retained input replay, the unmodified CRM test and subsequent sequential browser runs passed. Do not run several model-heavy sessions together on this machine. No physical Android handset, human speech corpus, external account, public sharing, live road engine, remote geocoder or independent survey was used.
