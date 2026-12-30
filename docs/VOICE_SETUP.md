# Voice setup and rollback

Use the existing FlowFiles installation and deployment safeguards in [Operations](OPERATIONS.md). Use loopback demo mode with a disposable gallery for local trials. Production needs authenticated access to every API route through the existing gateway. A browser microphone needs localhost or HTTPS.

## Windows installation

Start PowerShell in the repository on D. Use the existing project virtual environment and install the ordinary Python and frontend dependencies first. The optional voice stack was exercised with Node 24 and Chrome on Windows. The following commands confine working paths to D and disable cloud calls for this shell.

```powershell
Set-Location -LiteralPath D:\FlowFiles-Merged
New-Item -ItemType Directory -Path tmp -Force | Out-Null
$env:TEMP = "$PWD\tmp"
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = "$PWD\tmp\pip"
$env:npm_config_cache = "$PWD\tmp\npm"
$env:HF_HOME = "$PWD\tmp\hf"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\tmp\pw"
$env:PYTHON_DOTENV_DISABLED = "1"
$env:OPENAI_API_KEY = ""
$env:FLOW_CLOUD_DAILY_CALLS = "0"
$env:FLOW_MODE = "demo"
$env:FLOW_DATA = "$PWD\tmp\voice-sandbox"
$env:PATH = "$PWD\.venv\Scripts;$env:PATH"
python -m pip install --only-binary=:all: -r requirements-voice.txt
python voice_assets.py
npm.cmd run typecheck
npm.cmd run build
```

`voice_assets.py` downloads only the four pinned files under `models/voice/base`. It rechecks size and upstream Git blob identifiers or weight SHA-256. A corrupt file fails closed. Quarantine the damaged model outside the checkout and rerun the installer. No automatic model downloads occur during inference. Install the normal project models separately, including the Piper configuration and weights. Pre-existing weights are checked against `models/runtime-manifest.json`. Keep recordings, browser profiles, model binaries and demo galleries outside version control. Allow additional space for the virtual environment, npm, builds and tests.

Use a fresh directory for a disposable demo. These commands use an existing authorized local demo copy. Substitute another prepared disposable copy if necessary. Start with the app idle and the source SQLite database checkpointed.

```powershell
if (Test-Path -LiteralPath $env:FLOW_DATA) { throw "Choose a new sandbox directory" }
Copy-Item -LiteralPath tmp\v3gallery -Destination $env:FLOW_DATA -Recurse
python -m uvicorn server:app --host 127.0.0.1 --port 8804 --no-access-log
```

The prepared gallery, real data, model files and test media are intentionally absent from Git. If the preview already runs, open [the workspace](http://127.0.0.1:8804/) and choose Explore demo account. Do not start another server on the same port.

## Operate the assistant

- The sliders beside the search microphone open settings. Local Whisper with an English hint and manual review is the initial input mode. Choose automatic, Kannada or Hindi as needed. Response language is separate. Retained choices do not start the microphone.
- Select Speak or use Alt+V. Grant the browser access if desired. Finish ends an utterance. Review the final wording and confirm names, IDs and times. Send question invokes the existing assistant. Type copies a transcript to the search bar. Esc stops voice. Close returns to the workspace.
- Read answers aloud is opt-in. Local preferred chooses a matching Indian English device voice where available. Choose Piper for measured speech bars and predictable local English playback. Only device voices marked local appear. When no matching Indic voice exists, choose English replies or use text. Device rate and volume changes may take effect on the next utterance.
- Start conversation explicitly enables automatic final submission and rearming for that session, subject to uncertainty checks. Keep private or background conversations away from the mic. Pause, Stop, Escape, Type, closing the dialogue, hiding the tab, inactivity or the five-minute ceiling limits capture. Use Interrupt or Alt+V during speech. Voice commands are recognized on an open turn. There is no always-on wake word.
- Review each meeting on screen. Only the existing on-screen Confirm control commits. Check the client, property and Bengaluru time. Cancel a proposal with its Cancel button. Stopping audio alone leaves the proposal visible. Clear conversation discards the thread.
- If access fails, check the site microphone permission, default input device, secure origin and local model availability. Retry with a language hint, use a headset or choose Type. The application server must remain reachable even without public internet. Browser recognition may use an external service.

## Optional network providers

Both network routes require separate informed selection in Voice settings for the current tab. Browser recognition can send audio to the browser vendor. It is outside the OpenAI budget. OpenAI voice sends final audio for transcription or formatted answer text for synthesis. Only send content you have permission to disclose. Text routing and visual review remain separate Profile controls.

The server requires a server-side `OPENAI_API_KEY` and a positive `FLOW_CLOUD_DAILY_CALLS`. Zero leaves OpenAI calls off. To enable in a separately authorized deployment, provision the key through the server secret store, set a deliberate positive daily allowance and provider spend controls, restart, review the local usage status and opt in for this tab. Do not place secrets in Vite variables. Requests, including failures and individual synthesis chunks, can consume the shared allowance. UTC rollover and provider-reported token counts apply. This limit does not guarantee a currency ceiling. A ChatGPT subscription is not an API budget. No live cloud request was made for this implementation. See [architecture](VOICE_ARCHITECTURE.md) before enabling.

## Rollback

Voice needs no new database tables or index migration. The integrated upstream calendar service initializes settings, owner, provider-window, reminder, sync and conflict tables and can add an owner column to calendar_sync. Verify that initialization on a disposable copy before deploying. Preserve an application-consistent pre-upgrade backup for rollback. Stop the Phase 3 preview, keep authorized backups and build the existing `v3.0-phase2` tag in a separate clean checkout with its documented dependencies. Point a fresh disposable instance at a compatible copy and run the prior regressions. Keep existing branches, production data, secrets, model caches and backups in place. Alternatively leave the branch installed, reset voice preferences and use typed search. No Git history rewrite is necessary.
