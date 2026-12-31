# FlowFiles Real Estate

An AI-assisted real estate CRM and geospatial workspace for managing BDA parcels, client interests, site-visit photo evidence, and scheduling—with natural-language search and optional voice interaction.

## Key Features

- **Geospatial & Map Workspace**
  - Interactive Leaflet map with BDA parcel boundaries, status coloring (available, reserved, sold), and area comparisons.
  - Spatial search, camera/listing evidence review, and visit planning.
- **Visual & Photo Evidence Search**
  - Upload single photos or bulk folders with EXIF/GPS inspection and duplicate detection.
  - Offline OCR and local visual search to query site photos by features (e.g. compound wall, trees, landmarks).
  - Explicit verified-site linking so unverified location estimates never overwrite parcel pins.
- **Conversational & Voice Assistant**
  - Natural-language queries across plots, client stages, notes, photos, and calendar events.
  - Local intent classification (`language.py`) using a quantized MiniLM sentence encoder.
  - Optional voice input (`Alt+V` to start/interrupt, `Esc` to stop) and local Piper Lessac speech synthesis.
- **Client & Calendar Management**
  - Track client stages (`Confirmed`, `Continue meeting`, `Enquiry`, `Rejected`, `Closed`, `New`) independently per parcel interest.
  - Draft-first meeting scheduling and cancellation with explicit confirmation, plus optional Google Calendar OAuth integration.

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite, Leaflet (`leaflet`, `leaflet-rotate`), Lucide icons
- **Backend & ML:** Python (`server.py`, `assistant_engine.py`, `geo_api.py`, `visual_search.py`, `voice_service.py`, `calendar_api.py`)
- **Mobile:** Capacitor Android (`@capacitor/android`)

## Quick Start

### Windows Demo (Local)
Double-click **`Start FlowFiles.cmd`** in the repository root to start the local API and built React client at `http://127.0.0.1:8777`.
- Use **Explore demo account** (or `demo@flowfiles.local` / `demo`).
- Set `FLOW_NO_BROWSER=1` before launching to skip opening a browser window.

### Development Setup
1. Install Node dependencies and build the frontend:
   ```bash
   npm install
   npm run build
   ```
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *(Optional voice dependencies: `pip install -r requirements-voice.txt`)*

## Verification & Tests

Run the following checks before pushing changes:

```bash
npm run typecheck
npm run build
npm run test:backend
npm test
```

## Repository Notes

- Local-only runtime assets (`models/`, `test-data/`, `FlowFiles-Review/`, credentials, and recordings) are excluded via `.gitignore` and should not be committed.
- Cloud AI features are opt-in and gated by an explicit daily request cap.
