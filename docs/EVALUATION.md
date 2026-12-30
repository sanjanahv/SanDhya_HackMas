# Independent evaluation protocol

Keep developer regressions separate from frozen evaluation. Do not tune on the
final test set. Obtain permission for any new photographs and retain provenance.
Never manufacture observation labels or coordinates.

For NLP, independently author and freeze at least 200 questions spanning
negation, Boolean scope, multiple entities, anti-joins, unknown names, ambiguous
references, date ranges, month/year boundaries, speech errors, unsupported data,
and action review. Record exact-answer correctness, safe clarification and answer
coverage separately. Inject app_clock.override for date-dependent tests.

For vision, use unseen source listings/sites and check exact and perceptual
duplicates against training and development assets. Have reviewers label every
relevant photo for each query, including absent concepts, hard negatives, colors,
and 2D relationships. Report visual-only and hybrid Hit@k, recall@k, MRR/nDCG and
false-acceptance/coverage curves. Include annotation disagreement and confidence
intervals. Choose an acceptance threshold on validation only; keep accepted=false
until a matching model/index calibration artifact has been evaluated.

Benchmark the existing CLIP pipeline against SigLIP 2 Base with the same frozen
labels and hardware. Treat Florence-2 captions/grounding and Faster Whisper local
ASR as optional experiments. Pin exact model revisions, inspect code/licenses,
cache on D:, measure RAM, latency, identifier errors and quality. No candidate is
promoted just because its upstream benchmark is better. Never automatically run
remote model code or download during an offline demo.

Benchmark with python scripts/benchmark.py --output tmp/benchmark.json. Declare
hardware, versions, sample count, warm/cold state and concurrency. Proposed targets:
record lookup warm p95 <=300 ms; 100-image search warm p95 <=1 s; image indexing
p95 <=8 s. Report misses openly. These are targets, not existing measured claims.
