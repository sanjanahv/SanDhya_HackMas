# FlowFiles Real Estate V3.0 · Phase 3 implementation report

## Executive summary

Phase 3 adds local speech recognition, editable interim-to-final transcripts, spoken answers, half-duplex conversation, press-to-interrupt and immediate text fallback. It runs through the existing assistant and approval workflow. The strongest demonstration is a reviewed English turn using the local recognizer and Piper, followed by a scoped follow-up and a visual calendar preview. Human accent and microphone reliability remain the largest open questions. Keep a person in control of names, identifiers and calendar changes.

Work began on `feature/phase3-voice` at the annotated Phase 2 release `38d67a185ed92696f523618b1a09da85d138fcba`. GitHub main advanced during development. Commit `e8ea6cf` incorporates `edc46aa3b629b0b04b750c735fd75b6a272f6ab7` into this feature branch and preserves the calendar, premium workspace and analytics work. No change to main was published by this work. The exact publication SHA is verified against [the feature branch](https://github.com/Dhyan-M/Real-Estate-Flow-Files/tree/feature/phase3-voice) in the delivery report.

## Eight requirements

| Requirement | Status | Evidence and outstanding work |
| --- | --- | --- |
| Natural female voice | Implemented but partially verified | Chrome enumerated Heera for Indian English. Piper generated real speech and played in Chrome. Regional pronunciation and naturalness need listeners. |
| Interruption | Implemented but partially verified | Stop, keyboard and microphone cancellation, paused playback and synthesis cancellation were exercised. 50/50 controlled playback stops. No automatic acoustic barge-in. |
| Real-time transcription | Implemented but partially verified | Real local incremental and final decoding of a synthetic input. Optional browser provider simulated. Latency depends on CPU load. |
| Indian accent recognition | Partially implemented | Two en-IN synthesis sources tested. Names and codes need review. Independent human accuracy and native Hindi and Kannada audio are unverified. |
| Continuous conversation | Implemented but partially verified | Explicit start, rearming, scope, duplicate suppression, auto-stop and hidden-tab release. Controlled browser transcripts, no field test. |
| Listening and speaking waveforms | Implemented but partially verified | Real RMS samples and decoded WAV playback in Chrome. Device synthesis does not expose PCM. No invented device waveform. |
| Adjustable speed | Fully implemented and verified | Selectable 0.75×–2×. Confirmed Piper playback at 1.15× and exercised 2×. Device engines control supported rates. |
| Text fallback | Fully implemented and verified | Denied and absent mic simulations, editable final, typed input, failed playback and continued record search. |

## Evaluation

See [benchmark evidence and reproduction](VOICE_BENCHMARKS.md) for denominators, per-language results, resource usage and latency. All 60 supplied prompts and eight additional prompts have fixtures. Ten controls are checked in the frontend grammar. Scored clean-text business checks passed 40/40. No human recordings were available. Quiet synthetic English measured 19.71% WER, rising to 34.67% with noise. Windows Indian English synthesis measured 12.17% and 16.52% WER. Mixed Romanized input was weak. Clean native-script Hindi and Kannada queries reached localized responses. English TTS is unsuitable as proof of native speech accuracy.

During the pre-integration browser profile, median time from the estimated end of the input to the playing event was 2.816 seconds, p95 4.057 seconds. These figures are for ten repetitions of a single warm synthetic input. The final upstream-integrated browser run verified functionality, including the sidebar. It used screenshot waits and is excluded from timing results.

| Regression | Outcome |
| --- | --- |
| Python discovery | 64 passed locally. In the no-model CI configuration 62 passed and 2 model checks skipped. |
| TypeScript, calendar, voice formatting and production build | Type check passed. 9 calendar and 4 voice tests passed. Build passed with a 560.07 kB minified main JS chunk warning. |
| Legacy Python scripts | test_seven, check_assistant, test_intents, verify and landmark_test completed successfully on disposable data. |
| Phase 2 dialogue | 58/60 on the original contract. Cases 52 and 53 request property disambiguation instead of immediately previewing an ambiguous site. Same two misses as the starting release. Challenge 24/24 and held-out text 18/18. |
| Stress | 1,520 synthetic turns with 1,322 distinct strings. Zero invalid references, writes, unsafe drafts or exceptions. Separate 200 unknown-client probes. |
| Phase 1 image evaluation | Validation decision accuracy 95.83%. Test decision accuracy 87.5%, Recall@1 80.77%, Recall@5 84.62%, negative rejection 90.91%. Small fixed sample. Image code unchanged. |
| Browser | Assistant UI, workspace, desktop and mobile CRM smoke, Phase 1 overlays, Phase 2 dialog and decision tests, new upstream workspace acceptance, and Phase 3 voice suite all passed. Offline map tiles were unavailable as expected. |
| Safety | No unauthorized database writes in the voice fixture. Explicit confirmation, cancellation and stale-context guards tested separately on isolated copies. No automatic calendar mutation from speech. |

### Integration findings

The previous microphone and waveform could acquire separate streams. The new capture service owns a single stream and sends only finalized business text for search. Unknown locations no longer return unfiltered stock. A property with no active interest no longer yields an unrelated client. Stale or out-of-range ordinal selection asks for clarification. Calendar routing respects the integrated working-hours policy. Exact-time availability requests require a duration and return only the requested time. Cancelling a proposal cannot silently become a request to delete a recorded meeting. Legacy UI test locators now identify the intended Notes field and mobile navigation buttons after the new workspace added matching labels.

### Integrity and privacy

- No change to the permanent SQLite file, photographs or sidecars across 301 starting hashes. SQLite integrity returned OK. The snapshot held 52 clients, 96 properties, 62 meetings, 19 sold sites and 100 photographs. All 100 original image hashes matched. The complete database hash covers historical sales and associations. Five existing model weights and four ASR asset files passed integrity checks. The reindexed disposable gallery passed the existing visual evidence and overlay checks.
- No operation targeted the protected backup for writing. All 635 inventoried non-temporary source, data and asset files retained their sizes and modification times. An existing browser profile under its temporary folder showed 16 additions, 9 removals and 20 changed entries at comparison time. All observed differences were confined to that profile. The comparison excluded secrets, build outputs, Git metadata, dependency trees and bytecode. It does not establish an entirely unchanged backup directory.
- Automatic checks of 64 runtime source candidates found no literal demo names, acceptance questions, dated fixtures or numbered property shortcuts in the Phase 2 scan. A Phase 3 phrase scan flagged command grammar and ordinary words such as continue and pause. Inspection found no complete business prompt-to-answer lookup. Test fixtures are separate. Initial search suggestions were shortened to intent labels.
- Fifty randomized database changes each altered the answer and formatted speech without retraining. Three pairs also generated different WAV hashes. Fifty new unknown names remained unresolved. These checks establish record dependence. They do not measure intelligibility.
- No paid OpenAI call or microphone upload was made. Test and preview cloud budgets were zero, with simulated cloud transports for consent, failures and quota handling. Actual OpenAI usage for the implementation was zero calls and $0. No provider invoice was queried. No secret values, records, photographs, model binaries, recordings, node_modules or browser profiles are part of the Phase 3 diff. Operator consent, deployment controls and real-world provider verification remain necessary.

## Files, installation and operation

| Area | Files |
| --- | --- |
| UI | VoiceAssistant.tsx, useVoiceSession.ts, voiceCapture.ts, voicePlayback.ts, voiceText.ts, voice.css, Answer.tsx, Waveform.tsx, Workspace.tsx, AssistantSettings.tsx, main.tsx and api.ts |
| Server and planning | voice_service.py, voice_queries.py, voice_assets.py, speech.py, server.py, dialogue.py, meeting_plans.py and calendar_conversation.py |
| Test and measurement | tests/test_voice.py, tests/voice_text.test.mjs, tests/voice_prompts.json, test.mjs, scripts/voice_eval.py, scripts/voice_mutation.py, scripts/voice_india.ps1, scripts/voice_profile.mjs, scripts/phase3_render.mjs and scripts/voice_movie.py |
| Operations | .gitignore, requirements-voice.txt, README.md, PHASE3_PROGRESS.md, this report, VOICE_ARCHITECTURE.md, VOICE_SETUP.md and VOICE_BENCHMARKS.md |

The optional dependencies are faster-whisper 1.2.1, CTranslate2 4.9.5, PyAV 17.1.0, websockets 16.1.1, psutil 7.2.2 and imageio-ffmpeg 0.6.0. Existing Piper 1.9.2 remains available. The integrated upstream reports also required openpyxl 3.1.5, et-xmlfile 2.0.0 and reportlab 4.4.10. See [model selection, alternatives, license and privacy notes](VOICE_ARCHITECTURE.md) and [installation, provider controls, migration and rollback](VOICE_SETUP.md). The voice changes add no persistent schema. The integrated calendar changes include their own additive initialization.

The [running loopback preview](http://127.0.0.1:8804/) uses a disposable gallery and a disabled cloud budget. Local `renders/Phase3-01-Workspace.png` through `Phase3-16-Sidebar.png` include idle, listening, interim words, correction, thinking, waveform, interruption, continuous mode, settings, speed, multilingual text, meeting preview, typing, a 390 px phone viewport and sidebar. `renders/Phase3-Voice.mp4` shows timestamped browser captures with synchronized synthetic audio. The video and screenshots contain local demo data and stay out of Git.

## Technical assessment

**7.5/10 for a supervised showcase.** The strongest engineering is the shared evidence and confirmation workflow, local inference and verification against changing records. The largest product risks are names and identifiers under noise, limited native speech evidence, dependence on device voices and the lack of acoustic full duplex. The next validation milestone is an authorized speaker-separated Indian English, Hindi and Kannada corpus with genuine room noise and multiple microphones. Preserve review before submission and visual confirmation for all consequential actions.
