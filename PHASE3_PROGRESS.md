# Phase 3 voice progress

## 00 · Branch and recovery
Fetched origin and verified clean main and annotated v3.0-phase2 at 38d67a185ed92696f523618b1a09da85d138fcba. Created feature/phase3-voice at this exact tip. No existing Phase 3 branch, uncommitted work or additional remote main changes. No models or dependencies installed yet.

Resume with git status, git log and the latest checkpoint here. Keep work on this feature branch. Use the D-drive environment, override FLOW_DATA to a disposable directory under tmp, disable dotenv and cloud calls and use synthetic inputs only. Preserve the original backup and permanent storage. Pending inventory, baseline, audio services, session controls, browser integration, benchmarking, documentation, preview and branch publication.

## 01 · Inventory and local provider
- Verified D-drive checkout, prior reports, current voice and NLP call paths. Browser recognition previously submitted a first final segment immediately and Waveform opened a separate microphone stream. Retain existing CRM endpoints, profile scopes and confirmations. Replacing capture with a single audio owner and cancellable, half-duplex turn-taking.
- Initial 301 permanent file hashes matched Phase 2. Local inventory tmp/p3baseline.json, protected backup metadata tmp/p3backup.json, isolated data tmp/phase3-qa. Existing API key configured, request cap off. No external audio or API calls.
- Ryzen 5 5500U, 12 logical CPUs, 16.46 GB RAM with 2.46 GB available and 140.55 GB free on D. Added optional packages in requirements-voice.txt in the D venv. voice_assets.py verifies pinned faster-whisper-base (MIT, 147.9 MB). No other ASR model downloaded. New ignored paths in .gitignore.
- Phase 2 Piper synthetic probe cold 1760 ms and five warm renders 149–207 ms. Three local int8 recognitions of this single synthetic utterance 1207–1424 ms with 516 MB peak process memory. No human benchmark. Next voice service, controls, scenarios and evaluation. See tmp/p3baseline.log.

## 02 · Transport and dialogue
- Previous checkpoint f2debee. New voice_service.py, voice_queries.py and tests/test_voice.py. Registered bounded PCM recognition and WAV synthesis services in server.py, verified Piper assets in speech.py and routed spoken requests through dialogue.py. Local partial windows, final-only cloud opt-in, request limits and in-memory counters. No schema changes.
- 52 discovery tests passed on the disposable baseline including six new tests. Cloud interactions mocked. CPU work already in progress can finish after cancellation. Browser cancellation and stale-result guards still to implement. Next integrate session, waveform, playback, run evaluation and finish release checks.

## 03 · Browser integration
- Previous commit 00fabe6. VoiceAssistant.tsx, voice.css, useVoiceSession.ts, voiceCapture.ts, voicePlayback.ts and voiceText.ts now own consent, review, commands, turn-taking and cancellation. Connected main.tsx, Answer, Workspace, AssistantSettings, api and Waveform. Updated test.mjs to opt into the simulated browser provider. No auto-restored mic or full duplex.
- 52 discovery and 5 calendar checks passed, TypeScript and production build passed with Vite size warning. Voice-only location guard fixed after an unknown neighbourhood returned all sites. New regression checks for known and unknown layouts.
- Preliminary offline evaluation of 58 synthetic English prompts had 19.71% WER in quiet, 34.67% with noise. Six Romanized mixed-language prompts performed poorly with the English generator. Keep review on. Evaluation script and fixtures pending their own checkpoint. Next verify actual UI, repeated turns, playback, preservation and full regressions.

## 04 · Regression and real browser evidence
- Previous commit ec9d3fe. All four pre-existing browser scripts passed after selecting Piper explicitly in the audio meter test. Device speech on this PC preferred Microsoft Heera and supplies no PCM meter. Fixed clip rate at load, confirmed 1.15× during playback and tested stop, pause, resume, keyboard and mic interruption. Browser suite scripts/phase3_render.mjs produced 15 local PNGs and timestamped frames, including one real local ASR turn driven by Piper. Browser recognition events and permission failures are simulated. No mic or live cloud calls.
- Added tests/voice_prompts.json, tests/voice_text.test.mjs, scripts/voice_eval.py and scripts/voice_india.ps1. Windows en-IN synthesis generated 100 local test WAVs on D, WER 12.17% and 16.52% across two voices. Zero human samples. Scripts for latency and stress testing in verification. Clean transcript subset 40/40. Four Node formatter tests passed.
- Revised dialogue.py, meeting_plans.py and voice_queries.py to guard unlinked interests and stale ordinals, reuse ordered groups and resolve additional number forms. 53 discovery tests passed, including multi-turn scope. Five legacy Python scripts, Phase 1 evaluation splits and Phase 2 stress/challenge/holdout executed. Original Phase 2 contract 58/60 with the known two safer clarifications. Pending final test rerun, benchmark report, preservation checks, docs, local preview and feature push.
