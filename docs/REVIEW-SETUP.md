# FlowFiles independent review

The application is extracted directly into the repository root. Open this folder in Codex and run setup here. Read README.md for architecture and data sources. Use paths relative to this folder. Keep the demo local and use fictional records.

This review export omits the developer's .env, live database, private uploads, browser sessions, installed dependencies, local logs and build caches. It includes the 100 listing images from manifest.json. Listing locations are approximate. The selected development fixtures in tmp/plots include 70 road-training images and four upload probes. The listing index contains only the reference IDs the training script reads. The external CamVid training corpus is excluded. Retain third-party attribution and check reuse terms before publishing.

No API key is needed for local review. Do not add personal credentials to the shared copy. Date-sensitive tests use the original demo snapshot and may give different answers on fresh dates. Run browser tests on a disposable copy only.

## Full build

Includes the local model weights and compiled frontend. On Windows open Command Prompt inside the extracted project directory. Install Python 3.11 x64 first. Run these commands in order.

~~~bat
call D-env.cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe store.py
.venv\Scripts\python.exe launch.py
~~~

Allow time to index the 100 listing images on the first run. This creates a fresh demo database. For later runs use Start FlowFiles.cmd. Open http://127.0.0.1:8767 and choose Explore demo account. For frontend development install Node.js 24 and run npm ci followed by npm run build.
