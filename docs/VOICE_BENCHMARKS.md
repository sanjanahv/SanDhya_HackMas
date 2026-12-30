# Phase 3 evidence and limitations

## What was measured

These are local development measurements on Windows with a Ryzen 5 5500U, 12 logical processors, about 16.46 GB of physical memory and 2.46 GB available during the initial survey. D had about 140.55 GB free. Inference used CPU int8 with up to four threads. The ASR assets occupy 147,882,941 bytes. Five pre-existing model weights total 282,897,703 bytes. The voice-only distribution occupied 586,188 bytes. The integrated build with the upstream dashboard occupies 631,401 bytes. No GPU benchmark or total system memory peak was taken.

The fixture contains all 60 requested prompts and eight additional authored prompts. Ten short controls use the client command grammar. Text checks ran in an isolated in-memory database with a pinned Bengaluru clock. The record-level rubric scores 40 of 68 prompts, including counts, links, IDs, date-based event membership, missing clients and safe refusals. All 40 passed on clean text. Unscored prompts include conversational follow-ups and safety requests. The script checks zero writes across the suite. This is not a 68/68 correctness claim.

There were **zero real human recordings, zero human speakers and zero independent held-out speech samples**. No model was trained or tuned on personal recordings. The audio set covers 64 distinct prompt strings, with 164 distinct synthetic source renders across three voices. The same 64 Piper waveforms were also evaluated with added noise in a separate run, for 228 recognition trials. Repeated prompts, synthetic voices and noise variants are correlated. A separate browser sample was repeated for timing. It is outside these accuracy counts. The requested independent 500-query target and language and device quotas remain outstanding. No synthetic count substitutes for human data.

## Speech recognition

| Source | Trials | WER | CER | Answer checks | Same result kind | Exact name | Correct property | Date phrase |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Piper English, quiet | 58 | 19.71% | 11.22% | 21/30 | 40/48 | 0/4 | 1/3 | 5/6 |
| Piper English, added noise | 58 | 34.67% | 20.47% | 15/30 | 29/48 | 0/4 | 0/3 | 5/6 |
| Windows en-IN voice 1 | 50 | 12.17% | 7.00% | 18/22 | 34/40 | 0/2 | 0/1 | 5/5 |
| Windows en-IN voice 2 | 50 | 16.52% | 8.54% | 18/22 | 34/40 | 0/2 | 1/1 | 4/5 |
| Piper Romanized mixed, quiet | 6 | 75.86% | 29.65% | 2/6 | 4/6 | 1/2 | — | 1/1 |
| Piper Romanized mixed, added noise | 6 | 93.10% | 45.93% | 2/6 | 4/6 | 0/2 | — | 1/1 |

The Windows sources were Heera and Ravi, in local enumeration order. They used the same 50 English prompts. Name scores require a verbatim match after normalization. In particular they count the supplied spelling variant as spoken. ID accuracy compares resolved site sets. Date phrase is the presence of selected relative or time expressions in the transcript, not a complete calendar extraction metric. The event checks include the next appointment on a fixed clock. Kind is a routing proxy and cannot establish correctness. Scoring reused the recorded synthetic ASR outputs after dialogue changes. There is no independent test split for these samples.

WER and CER use summed Levenshtein distances over normalized words or characters divided by summed reference lengths. Lowercase and punctuation normalization preserve Indic marks. Number words versus digits can score differently even when resolved correctly. The noisy condition adds seeded Gaussian noise at a nominal 10 dB signal-to-noise ratio before clipping. It is not field audio. Exact clean-versus-decoded selected answer field agreement was 38/48 in English, 24/48 with noise, 32/40 and 33/40 for the Indian English sources and 0/6 for each Romanized run. Lexical metrics include control utterances, while business metrics exclude them. The clean commands all passed an anchored grammar test. Speech control recognition is less reliable than that text result.

- English has usable quiet utterances, with significant errors on names, short commands and numbers. The 10% target was missed.
- Indian English synthetic error straddles the 15% target. No human-accent accuracy has been established. Neither the name nor identifier sample supports a 95% claim. Review is the initial setting.
- Kannada clean text passed 6/6 record checks, including two native-script prompts and four Romanized or mixed prompts. Hindi clean text passed 4/4, including two native-script prompts and two Romanized prompts. English Piper cannot provide a valid native-language voice corpus. Neither language had a native recording, WER score or local synthesis listening test. The English voice rendering Romanized words is a stress test only.
- For the supplied sequence, the synthetic property fixture contains just one linked match after the tree filter. The second selection is declined. No customer or appointment is silently substituted. A separate two-property regression follows a valid chain through interests, meeting, comparison, area and cleared invalid selection.

## Timing

Before the upstream calendar and workspace integration, ten warm browser turns used the same roughly 3.5-second locally generated query injected as a MediaStream. The production worklet, VAD, partial and final local inference, assistant, Piper and audio player ran in Chrome. No screenshot delay was added to this profile. P95 is the nearest rank, hence the maximum of ten. Times are milliseconds. Component medians need not add up.

| Operation | Median | p95 |
| --- | ---: | ---: |
| Click to simulated track grant | 49 | 77 |
| Track grant to final request, including speech | 4461 | 4471 |
| Estimated end pause after input WAV | 798 | 807 |
| Final recognition request | 1463 | 2339 |
| Assistant request including transport | 112 | 494 |
| Synthesis request to response headers | 199 | 350 |
| Response headers to playing event | 31 | 42 |
| Estimated end of speech to playback | 2816 | 4057 |
| Click to playback including speech | 6525 | 7770 |

The test injects 250 ms before the sample and uses the generated file duration as its end marker. Real permission interactions and physical speaker latency are unmeasured. Fifty of fifty replay stops reported paused audio. The separate UI run verified interrupt by microphone button and Alt+V, pause/resume, cancellation during synthesis, failed synthesis, repeated cancellation, duplicate and late transcripts, silence expiry, permission errors, hidden-tab release, session continuity, manual editing and text fallback. No active stream/playback overlap was observed. There were zero early endpoints across ten repeated turns. Four isolated synthetic controls (silence, fan-like tone, key-like pulses and low rumble) produced zero final requests. This does not establish an acoustic self-trigger rate, real traffic resistance or laptop/headset performance. Background conversations, low or excessive analog gain, real hardware unplugging and true full duplex remain unverified.

| CPU evaluation | ASR median / p95 ms | Piper median / p95 ms | Python peak MB | CPU seconds / wall seconds |
| --- | --- | --- | ---: | --- |
| 64 quiet English and Romanized | 1201 / 1432 | 148 / 219 | 605.2 | 409.11 / 97.22 |
| 64 with added noise | 1209 / 1517 | 159 / 244 | 633.6 | 412.47 / 94.63 |
| 100 en-IN synthetic | 1095 / 1366 | Windows source prepared separately | 443.2 | 452.78 / 115.53 |

The quiet evaluator averaged approximately 4.2 CPU cores, the noisy run 4.4 and the en-IN run 3.9. These include test harness work. Browser and OS peaks are separate. The pre-upgrade Piper probe measured 1760 ms cold and 149–207 ms for five warm renders, peaking near 239 MB. A pre-integration CPU compatibility probe took 1207–1424 ms for three decodes of a single synthetic utterance. The old browser recognizer was not run against a vendor server. There is no comparable Phase 2 microphone-to-audio baseline and no supported speedup claim. Piper rate, waveform and actual WAV playback worked. Naturalness, regional pronunciations and voice preference still require listeners.

## Reproduction and privacy

Use [setup](VOICE_SETUP.md) first. Test scripts require the project dependencies, D-drive temporary directory, installed local assets and an authorized local gallery. The legacy suites also require their existing fixtures. Run sequentially to avoid loopback port conflicts.

```powershell
python -m unittest discover -s tests -v
node --test tests/voice_text.test.mjs
npm.cmd run test:calendar
python scripts/voice_mutation.py
python scripts/voice_eval.py --text
python scripts/voice_eval.py
python scripts/voice_eval.py --noise
.\scripts\voice_india.ps1
python scripts/voice_eval.py --india
node scripts/phase3_render.mjs --profile
node scripts/phase3_render.mjs
```

Run `python scripts/voice_movie.py` with the disposable `tmp/voice-ui-...` path printed by the final browser run. This encodes the timestamped real screen captures and synchronizes the generated question and Piper answer. The demo uses software audio input, an explicitly edited final transcript and a 760 ms wait in the test harness for the Thinking screenshot. Its timing is excluded from performance results. Network-browser, Indic and proposal UI scenarios use controlled browser transcripts. The final integrated browser run also exercises the assistant sidebar and saved a sixteenth screen. The generated images, MP4, model files, profiles and evaluation JSON stay local and are ignored by Git.

`--rescore` reuses matching synthetic outputs in `tmp`. For authorized field evaluation use `--manifest` with a private D-drive JSON array. Each row needs a relative mono PCM16 WAV file, query, pseudonymous speaker group, language, explicit consent flag, dev or heldout split and optional locale, tags and expected record fields. Example schema below uses placeholders. Place the manifest and audio under ignored private storage and never use client identities as speaker IDs.

```json
[{"file":"sample.wav","query":"<reference>","speaker":"<group>","consented":true,"language":"kn","locale":"kn","split":"heldout","tags":["quiet"],"expected":{"kind":"calendar"}}]
```

The loader rejects crossed split groups for speaker, recording hash or normalized reference text. Keep translated and paraphrase families in the same group by dataset design. Human runs store aggregate measures and per-row metrics without raw transcripts. The fixed CRM fixture must be appropriate for the references. Collect no recordings without permission. Independent multi-turn and acoustic interruption sessions require additional controlled collection. No private or human files were used in this evaluation.
