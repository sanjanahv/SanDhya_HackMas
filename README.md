# FlowFiles Real Estate

## V3.0 Phase 4 geospatial intelligence

Open **Map tools** to search the current view, inspect parcel area differences, review camera and listing evidence, generate a separate footer, or plan a visit. Voice and typed queries share the same local spatial service. The existing listing pins are estimates. No photo-to-parcel mapping was inferred from proximity.

Start with the [delivery report](docs/PHASE4.md), [architecture](docs/GEOSPATIAL_ARCHITECTURE.md), [verification and rollback](docs/LOCATION_VERIFICATION.md), [provider setup and licences](docs/MAP_PROVIDERS.md), [benchmarks](docs/GEOSPATIAL_BENCHMARKS.md) and [checkpoint log](PHASE4_PROGRESS.md). Install the updated requirements. Regional landmarks and road routing are optional. The private dataset, user photographs, map exports, credentials and recordings are excluded from Git.

## V3.0 Phase 3 voice assistant

Open the sliders beside search to choose the microphone language and optional AI-generated answers. Speak, review a transcript and send it through the existing assistant. Alt+V starts a turn or interrupts speech. Esc stops voice. Start conversation explicitly enables automatic turns. Keep manual review for names and identifiers.

See the [Phase 3 report](docs/PHASE3.md), [setup and rollback](docs/VOICE_SETUP.md), [architecture](docs/VOICE_ARCHITECTURE.md), [measured results](docs/VOICE_BENCHMARKS.md) and [checkpoint log](PHASE3_PROGRESS.md). The local model is optional and installed separately. Synthetic speech results do not establish human microphone or native-language accuracy.

## V3.0 Phase 2

Read the [implementation report](docs/PHASE2.md), [architecture and cloud controls](docs/NLP_ARCHITECTURE.md),
[benchmark results and reproduction steps](docs/NLP_BENCHMARKS.md) and [checkpoint log](PHASE2_PROGRESS.md).

The assistant queries current records with scoped memory, spelling suggestions, date windows, property comparisons
and evidence. Conversation history is temporary. Use Clear conversation to reset it. Meeting proposals are local
and expire in five minutes. Review the client, site and time before pressing Confirm. Edit and Cancel do not save a meeting.
Other calendars and messages are never updated by this decision endpoint.

The default cloud request limit remains zero. Language, vision and voice are separate opt-ins.
A supervised demonstration is recommended. The current evaluation uses synthetic and agent-authored data.
See the benchmark report for initial failures and follow-up retests.

## V3.0 Phase 1

Read the [implementation and benchmark report](docs/PHASE1.md) and [checkpoint log](PHASE1_PROGRESS.md).
Use the existing D drive environment and local model setup below. From a Command Prompt in the project root run
`call D-env.cmd`, `npm ci --prefix ocr --ignore-scripts --no-audit --no-fund` and `npm run build`.
New photos receive local observations automatically. Follow the copy-only migration in the report for an existing gallery.
OCR works offline after installation. The three evidence labels are provisional and do not represent calibrated probabilities.
The original ranking is available with `FLOW_VISUAL_V3=0`. The cloud budget stays opt-in.

## Audit hardening work

The canonical development copy is `D:/FlowFiles-Merged`. See
[implementation status](docs/IMPLEMENTATION_STATUS.md),
[operations and recovery](docs/OPERATIONS.md), and
[independent evaluation protocol](docs/EVALUATION.md).

Run `python -m unittest discover -s tests -v`, `npm run typecheck` and
`npm run build` before sharing changes. Visual search separates evidence-backed candidates from optional neighbours. Cloud calls require
an explicit daily request cap. Demo login is a local workspace identity;
production API access requires configured OIDC authentication.

## Repository setup

The application source lives directly in this repository root. React, TypeScript, Python and Android files retain their original relative paths.

Review archives in `FlowFiles-Review/`, ONNX weights in `models/`, and private listing photos in `test-data/` stay local and are ignored by Git. Restore these runtime assets from the `FlowFiles-Full/` folder inside the original full ZIP on authorized development machines, preserving source changes from Git. See START-HERE.md for installation.

## Run the installed Windows demo

Double-click **Start FlowFiles.cmd** in the repository root. Keep the terminal open. It runs the local API and built React client on http://127.0.0.1:8777 and opens a separate Chrome or Edge profile under the project tmp folder. If the window does not appear, open that URL. Press Ctrl+C in the terminal to stop. Set FLOW_NO_BROWSER=1 before starting to skip browser launch.

Choose **Explore demo account** or use demo@flowfiles.local and password demo. The avatar menu signs out. The browser remembers the demo session. This is a UI demonstration only. There is no backend authentication or authorization. Keep it on loopback, use fictional records and do not expose this server publicly.

## Spoken answers and client interests

Use the top field or microphone. A natural-language question about records opens a direct answer with the corresponding dates and client stages. Playback starts automatically for record and calendar answers. Use Stop, Replay or Mute spoken answers. A voice answer can contain personal information, so use headphones when appropriate. The microphone requires a compatible browser and permissions. The local Piper Lessac voice synthesizes the response in memory. Browser voices are a fallback. Recognition may use a browser service. If playback is blocked press Replay.

Example questions

- What is the status of Kartik Iyer's plot?
- When is my next meeting with Karthik Iyer?
- What about his notes?
- How many plots are available?
- Who is interested in BDA-084?
- Show me photos with trees and a compound wall.
- What's in photo 12?
- What meetings do I have tomorrow?
- What changed on my calendar?
- Schedule a meeting with Priya Reddy tomorrow at 4 pm.

A booking or calendar change request is only a draft. Review its client, site, time and date before saving. A cancellation requires the Delete confirmation. No record is changed simply by asking a question. All-day and timed event displays use the device's date and local timezone. The desktop and backend should use the same timezone. There is no personal Google connection until OAuth is configured. The in-app calendar grid holds local meetings. Live Google results appear in the assistant.

The initial migration added 44 fictional profiles to the original 8, preserved existing people and linked all 96 parcels. A grey parcel can have a rejected or exploratory enquiry without a reservation. The main assigned client and other enquiries are independent. Use Edit property to manage them. Confirming closes competing enquiries. Rejecting a secondary client preserves the primary client's status. The client sidebar summarises the highest stage across plots (Confirmed, Continue meeting, Enquiry, Rejected, Closed, New). Open a profile to inspect each individual interest. A plot’s state and a client’s stage may differ. Reference photos are fictional client interests, not claims about the identity of the photographed parcel.

language.py uses a frozen quantized [MiniLM sentence encoder](https://huggingface.co/Xenova/all-MiniLM-L6-v2) and a trained 14-class intent classifier. The 3,146 training examples come from 485 templates. Five-fold cross-validation groups variants of a template together and selects ridge strength by balanced accuracy. The handwritten evaluation includes reported issues and is a regression suite, not an estimate of production accuracy. See models/language/report.json for misses. Run python language.py to retrain the classification layer. questions.py resolves clients, dates, status, photos, calendar lookups and draft commands from live data. The system can misread uncommon phrases, missing details, indirect references, nuanced time expressions, complex combinations or visual features. Rephrase or open the matched record for verification.

The voice assets are from [Piper Lessac medium](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/lessac/medium). See models/language/MODEL_CARD for dataset and licence references. Review the model and runtime licences before redistribution. Run python check_assistant.py to test the registered names, a new client and a mocked Google event. npm test checks audio playback, the UI, camera simulation, search and updates against a disposable copy. Use the initial demo state for reproducible tests.

## Try it

1. Start at SMV 4th Block. The location selector zooms to a BDA parcel or the citywide overview. Click a coloured outline for the BDA serial number, original site number, area comparison, notes and status. Grey is available, yellow reserved and green sold. These colours are CRM demo states.
2. Open Plot photos → View all. Try "a vacant plot with a compound wall", "a tall palm tree", "SMV Layout" or "a white apartment building". The microphone submits the final English transcript through the same endpoint as text. You can edit and resubmit it. Browser speech processing may require an internet connection.
3. Add a photograph or upload a folder. Choose an existing client or enter a name, phone, optional email and notes. Assign a verified site or choose No verified site to keep it off the map. The original is retained. If you later verify a link, open the photo and choose Link verified site. Location estimates do not become parcel pins.
4. Open a meeting, press Done in the lower right, and select Continue meeting (yellow), Confirmed (green) or Rejected (grey). Rejection clears the site assignment and keeps the outcome in client history. Changes affecting a different client require confirmation. The Save changes button edits notes and scheduling independently. Google integration is optional.
5. Add photograph requests camera access. Use current location requests one device fix separately. Check accuracy and review any conflicts or out-of-region warnings. Retake, discard or choose a file as needed. Confirm a property explicitly or leave the photograph unassigned. Missing GPS remains unknown. Keep the tab open until the upload queue drains.
6. Folder import accepts common Pillow-readable images up to 30 MB and 50 megapixels each. For predictable results use JPEG or PNG. Choose a directory or multiple images. Review the per-photo site, client, location and notes. Uploading test-data should report duplicates. Geotagged contains distinct watermarked derivatives and can exercise a fresh bulk import. Byte-identical files are skipped. Importing a visually identical re-encoded file creates a new record. The original image is retained with its metadata.
7. An explicit photo client can differ from the assigned client. Only a vacant, unassigned site transitions automatically to Reserved. Sold sites retain their status and client.

## Source data and attribution

The gallery consists of 100 individually selected plot and surrounding landmark views from distinct Magicbricks listings. Ten represent SMV Layout and SMV Layout 4th Block Road. The remaining localities include Dodda Basti, Kengeri, Anjanapura and Banashankari. See manifest.json for exact source URLs, references and publisher-supplied approximate coordinates. Rights remain with the respective photographers and publishers. This is a private development dataset. Obtain reuse permissions before publishing or distributing it.

test-data holds the source JPEGs. Geotagged contains the location-labelled copies. The strip below the picture identifies the locality, approximate listing position and source number. It does not claim camera GPS or a capture time. The photo gallery does not establish ownership, current vacancy, availability or exact boundaries.

The map uses [BDA's public auction map](https://eauctions.bdakarnataka.in/map) and [the published KML archive](https://eauctions.bdakarnataka.in/kml.kmz), preserved as bda.kmz. parcels.py extracts the 96 valid polygons, including 14 in Sir M Visvesvaraya Layout. BDA-084 means auction serial 84. It is not a substitute for the original site number. Parcel vertices are used as supplied, without interpolation or simplification. Each marker centre is strictly inside its polygon. The geometry is auction reference data, not surveyed cadastral certification. Imagery may be offset or out of date. Approximate polygon area uses local latitude and longitude scale factors. Only 34 of the 96 outlines are within 10% of the record area. Larger discrepancies disallow automated assignment. This threshold is a demo quality check, not survey validation.

The 100 listing photos have no verified relationship to these 96 sites. They are searchable independently. Photos attached to real site records light up the matching markers. Status or client filters may correctly return zero for unassigned images. Earlier demo client and meeting associations were migrated by demo position only and do not refer to real clients.

## Local implementation

React, TypeScript, Leaflet and Capacitor provide the UI. main.tsx handles screens and CRM, Map.tsx handles layers, polygons and location focus, Import.tsx handles capture and queues, and api.ts handles transport and Google OAuth. FastAPI in server.py uses store.py for SQLite and local files, plus vision.py for CPU inference. Back up the entire storage folder while the server is stopped. Never share it with real records in it. tmp contains build caches, test databases, the demo browser profile and preparation logs. Do not publish tmp.

The included ONNX files use pretrained [CLIP ViT-B/32](https://huggingface.co/Xenova/clip-vit-base-patch32) for image and English text vectors and [DETR ResNet-50](https://huggingface.co/Xenova/detr-resnet-50) for object labels. The base encoders remain frozen. train.py learns multi-label ridge classifiers on 701 labelled [CamVid](https://s3.amazonaws.com/fast-ai-imagelocal/camvid.tgz) street frames. training.json documents held-out sequence group ROC AUC. Only building, car, tree and bicycle passed the 0.72 screening threshold. train_local.py fits a separate road-prominence score on 70 additional Bengaluru images across 41 listings and excludes all 100 demo listing IDs. local-validation.json records leave-one-listing-out AUC. These are exploratory ranking scores, not guarantees for new scenes. Neither head is a survey or vacancy detector. Pole, wall, colour and other open vocabulary queries rely on CLIP. Full images and four overlapping regions are embedded on upload. Concepts may be missed and the system can return uncertain results for absent features.

The training scripts use the local development data under tmp/plots. The pretrained and learned files in models are sufficient to run the app without training data. Keep tmp/plots for reproducing experiments. Run train.py and train_local.py in the project environment, restart the backend, and use a fresh database to completely re-index after retraining. The model files are in models. To restore them, use tokenizer.json and onnx/vision_model_quantized.onnx plus onnx/text_model_quantized.onnx from the CLIP repository. Save DETR config.json as detr.json and onnx/model_quantized.onnx as detr.onnx. Retain the upstream model licences.

Status, locality, site IDs, names and latest meeting are parsed with rules before normalized 512-dimensional vector scoring. Multi-condition visual queries combine the minimum and mean similarities with a small object overlap boost. The engine returns up to 12 near-top matches. Scores are similarity estimates, not probabilities. Inspect results, especially weak or absent features. The demo uses exact NumPy scans over SQLite vectors and a single FastAPI worker. For larger datasets move files behind a storage adapter and use PostgreSQL/PostGIS plus a vector index and durable job queue.

## Rebuild on Windows

Use Python 3.11 x64 and Node 24. Open Command Prompt in this folder and run the following when rebuilding from clean source. Keep the supplied models, manifest.json and test-data. The D-env script redirects temporary files and project caches to this project for that shell. Operating system files and preinstalled tools are managed separately by Windows.

```bat
rem Open Command Prompt in the repository root first.
call D-env.cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
npm ci
npm run build
.venv\Scripts\python.exe store.py
.venv\Scripts\python.exe launch.py
```

Run store.py to seed missing images. It skips existing hashes. To create a separate fresh demo set FLOW_DATA to another local folder before running store.py and launch.py directly. Do not run multiple writers against the same directory.

## Integrations

Copy .env.example to .env. Blank values enable local demo operation. Restart after edits. Never put a server secret in a VITE variable.

- Map layers use Esri World Imagery with World Transportation and OpenStreetMap streets with visible attribution. Internet is required for tiles. Review [Esri licensing](https://www.esri.com/en-us/legal/terms/full-master-agreement) and [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) before deployment. Use an authorized production basemap account and required attribution. No Google Maps key is needed for this build.
- Phase 4 searches local CRM and landmark labels. Enter the address manually if needed. Automatic reverse geocoding and the legacy district guess are disabled. The old GEOCODING_KEY setting no longer triggers a request.
- Enable Google Calendar API in a Google Cloud project, configure OAuth consent and test users, and create a Web client. Register the exact JavaScript origin http://127.0.0.1:8777 and put its public client ID in GOOGLE_CLIENT_ID. Use Connect Google Calendar. OAuth requests calendar.events permission and keeps the short-lived access token in memory. Connected creates, edits and deletes write to the primary calendar. When connected, the assistant also calls the primary calendar events list for one year either side of today. It matches by stored Google ID, private FlowFiles client ID, full name in the title or attendee details. It merges current results with local meetings for that query without persisting imported event data. Google-only events are read-only here. Open them in Google to make changes. Calendar updates include recently modified events in that window plus local activity. Remote deletion history is not imported. Reconnect after reload or expiry. No client secret is needed. Test with a separate calendar account.
- Device APIs require localhost or HTTPS and browser permissions. Speech support varies. A native Android OAuth flow, secure authenticated backend and permission review are required before distribution.

## Android

An Android project is included in android. The Python API and models run on a separate machine. They are not packaged inside the Android client. Deploy a secured HTTPS backend first. Set VITE_BACKEND to its origin without a trailing slash, then run the following in the D-env shell.

```bat
npm run build
npx cap sync android
npx cap open android
```

Use a compatible Android Studio, JDK and SDK on D:. Configure SDK and emulator storage there before building. The manifest declares camera, internet, location and microphone permissions. Test WebView permission handling, file selection, speech availability and OAuth on hardware. The API permits the Capacitor https://localhost origin. Never point a physical device at its own loopback for the desktop API. The native project was synced, not built or signed.

## Verification

Run .venv\Scripts\python.exe verify.py to check gallery pairs, embeddings, geometry and four previously unseen images in an isolated database. Close the server before running tests on a low-memory PC. Run npm test after npm run build with Chrome installed. test.mjs copies the demo database and media to a private temporary directory, starts a disposable API on port 8789 and uses a dedicated browser profile with simulated camera and GPS. Run against the supplied initial demo data. Tests assume that data has not been modified. Browser screenshots are stored in tmp. Live Google authorization, physical device sensors and speech recognition require manual verification with authorized accounts and hardware.


## Landmark search

Photos 31–100 have manually reviewed landmark descriptions and demo reference clients. Try “show me the plot with a yellow JCB”, “find the twin towers” or “which client is linked to photo 100”. Uploaded images can include an optional visible landmark. Full-frame and crop vectors, outdoor context prompts, detected objects and landmark word matches contribute to ranking. Scores are ranking signals, not probabilities. Run landmark_test.py to compare retrieval with and without descriptions. These examples were selected from the gallery and are not an independent accuracy benchmark.

The grid control toggles a boundary plan. Zoom in for vertex dots and site labels. Check area means the computed polygon area differs from the BDA record by over 10 percent. Listing coordinates are approximate and do not establish boundaries.

The microphone displays live input levels while recognition is active. The answer player displays levels from decoded local speech audio. Device speech fallback may lack waveform data. The app does not store microphone samples. Browser speech recognition may use an external service.



### Sale chronology

The assistant orders currently sold plots by the recorded transition to Sold. For legacy records without a timestamp, it uses the earliest completed Confirmed meeting matching the current client and site. Undated sales are included in inventory totals and disclosed separately in chronology answers. A sale confirmation records a CRM decision, not registration of a legal transfer. Run test_intents.py against the original demo data to test name resolution, temporal ordering, missing dates, ties, and state transitions on an isolated copy.

## Assistant v4

Close the previous FlowFiles terminal with Ctrl+C and run **Start FlowFiles.cmd** again. Refresh the browser. Profile now contains **Assistant settings**, **Projects** and **Activity history**. Existing users can keep the local assistant without adding credentials.

### Data and conversation

Try “Who was the last client we sold a site to?”, then “When did we meet her?”, “Show me that property” and “Previous client”. The assistant keeps one selection in memory. Clear the search or reload to reset it. Ambiguity may require a full name or BDA identifier. Site identifiers accept spoken digits such as “B D A oh eight three”. The assistant checks record IDs against the current snapshot and uses recorded dates when available.

Enter projects in Profile. Leave the date empty for open work and select the actual completion date when finished. “How many projects did we complete last week?” uses the previous Monday through Sunday in Bengaluru. The assistant reports missing project data when there are no records. Project dates are independent of meeting outcomes.

The first updated startup installs SQLite triggers. They track changes going forward, with no invented historical timestamps. The activity view shows the latest 200 changes, including site and client assignments, outcomes, meeting dates, photo links and project completions. The database retains earlier entries. Contact fields, meeting notes and image bytes are excluded from this log. The app stores local CRM assignments and sale decisions. No legal title records are imported.

### Optional OpenAI features

Use the server .env file beside server.py. Only with authorization, configure the server key and a positive FLOW_CLOUD_DAILY_CALLS ceiling locally, restart and enable the desired settings in Profile. See .env.example for model overrides. Keep the secret out of frontend code. This demo has no backend login enforcement. Keep the server on loopback. Only enable these settings for authorized data. Requests may incur charges.

- Language routing sends question text. The model selects a read-only function. The server checks names and dates and uses local records for answers. Calendar changes still require review. The local MiniLM classifier and record rules work without an OpenAI key.
- Visual review sends the question and up to eight locally ranked photos as resized images. Visible text and watermarks remain visible. The model may return zero matches. A photo outside this shortlist can be missed. CLIP similarity, DETR labels and landmark notes remain available locally.
- AI voice sends a microphone clip of up to 20 seconds for transcription and sends the spoken answer for synthesis. Playback can fall back to local Piper or browser speech. On transcription failure, type the question or turn off cloud voice. Browser recognition may itself require network access. Check model availability before a demo.

OpenAI references include [function calling](https://developers.openai.com/api/docs/guides/function-calling), [image inputs](https://developers.openai.com/api/docs/guides/images-vision), [transcription](https://developers.openai.com/api/docs/guides/speech-to-text) and [speech generation](https://developers.openai.com/api/docs/guides/text-to-speech).

### Repeatable checks

Run these in a Windows Command Prompt inside the project directory with the original demo dataset.

~~~bat
call D-env.cmd
python evaluate_assistant.py
python evaluate_retrieval.py
node test_workspace.mjs
python test_intents.py
python check_assistant.py
python test_seven.py
python verify.py
node test_assistant_ui.mjs
node test.mjs
~~~

The generated suite writes tmp/seven/evaluation.json. Its 13,500 scenarios reuse 4,629 distinct normalized questions. They exercise the local intent classifier and synthetic record fixtures. The visual cases use a stub ranker and speech errors are simulated. test_seven.py covers additional phrasings, transaction rollback, mocked Google data and mocked OpenAI calls. The browser test creates a temporary project on an isolated copy. None of these tests measures universal NLP accuracy.

On the selected 14 landmark examples, the expected gallery image ranked first 14 times with notes and 8 times without them. These examples come from the existing collection. verify.py separately checks upload, indexing and retrieval on four extra files. A previously unseen object or relationship may still be missed.


## Local search and navigation update

Use Ctrl+K or / to focus search. Start typing a client name, use the arrow keys to select a suggestion and press Enter. Escape closes the suggestions. Typing an entire question and pressing Enter runs it directly. For rapid searches, only the latest submitted query can replace the answer.

The client sidebar filters current stages by colour. Green means confirmed, amber includes ongoing discussions and enquiries, and grey covers inactive clients. The count refers to people. A map marker may represent several photos or clients. The photo strip scrolls by touch, trackpad or page arrows. Hover over a gallery thumbnail to emphasize its approximate location when the corresponding marker is in view. A search highlights its matching markers after the results panel closes. Reduced motion follows your system preference.

### Evaluation on the original demo snapshot

The local classifier scored 81.06% balanced accuracy in grouped cross-validation, previously 75.91% on the smaller corpus. Both runs classified 87 of the 97 fixed handwritten examples correctly. The encoder remains frozen. Explicit site identifiers take priority over unrelated predicted intents.

The image ranker combines six CLIP text prompts per clue, reduces the contribution of generic outdoor scenery and compares the full frame with four existing crop vectors. It uses the joint phrase alongside individual clues for compound searches. No gallery reindexing is needed. Scores are relative.

| Gallery search set | Before | After |
| --- | ---: | ---: |
| 14 development queries, first place without notes | 5 | 8 |
| 14 development queries, first place with notes | 14 | 14 |
| 19 additional paraphrases, first place without notes | 1 | 3 |
| 19 additional paraphrases, top three without notes | 3 | 7 |
| 19 additional paraphrases, top eight without notes | 8 | 12 |
| 19 additional paraphrases, first place with notes | 14 | 16 |
| 19 additional paraphrases, top three with notes | 17 | 18 |

The second set uses other gallery entries. Their existing descriptions inspired the questions after ranking changes were frozen. Only the exact target photo counts, even if another image contains a similar landmark. These are retrieval comparisons on 100 indexed demo photos. Neither set establishes accuracy on new uploads. Short landmark notes remain useful. The raw rankings from evaluate_retrieval.py are written to tmp/retrieval-report.json.
