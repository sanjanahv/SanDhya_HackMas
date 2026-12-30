# Phase 6 — Calendar and intelligent automation

Specification: user-shared `# FLOWFILES REAL ESTATE V3.0.txt`, sections 6.1–6.11.
Baseline: 38d67a185ed92696f523618b1a09da85d138fcba.
Branch: feature/phase6-calendar. Push feature branches only; do not merge main.

## Work chunks

1. Establish the latest baseline, preserve existing drafts, and run regressions.
2. Calendar interval model, configurable business hours/buffers and conflict checks.
3. Availability recommendations and confirmed conversational meeting operations.
4. Google calendar selection, disconnect/reconnect and durable bidirectional sync.
5. Configurable in-app/browser reminders with snooze/dismiss and deduplication.
6. Daily briefings, recorded-note summaries and expanded calendar UI.
7. Integration, failure/restart tests, real renders and documentation; commit/push.

## Current checkpoint

- Phase 1/2 implementations are present at the baseline. No changes to voice
  extraction or speech synthesis are in scope; Dhyan owns Phase 3.
- Early Phase 7/8 drafts are being preserved separately while Phase 6 is completed.
- External Google verification requires an explicitly connected disposable
  calendar. Mocked transport tests must be labeled as mocked.
- New runtime tables must be additive; existing records and private files remain
  untouched during verification. Use isolated data and block external transports.
- Work is in progress. No chunk is marked verified before its checks pass.

## Checkpoint 01 — scheduling foundation

- Added calendar_service.py and calendar_api.py for interval normalization,
  overlap/buffer checks, working-day/break policy and available slots. Calendar
  policy/cache/reminder tables are additive. Calendar writes recheck rules in the
  existing transaction and require explicit review for manual exceptions.
- Added duration edits to existing previews and a confirmed local cancellation
  path. Typed and transcribed text share the existing dialogue/decision pipeline.
- Added a compact daily briefing, recorded-note summaries and availability UI.
- Verified 49 Python checks passed, 2 model-dependent checks skipped; all five
  calendar transport tests passed; TypeScript passed. Phase 6 is not complete.
- Next chunk: calendar provider selection/disconnection, sync state/recovery and
  conflict resolution, followed by reminders and expanded agenda testing.

## After bd460cf

CalendarConnection, CalendarTools, API and server now support selection, provider revision checks, retry history and explicit resolution, seven-day agenda, working hours and browser reminders. Added sync log and conflicts tables. Reconnect and refresh to recover pending operations. Missing remote events require manual review. 49 backend checks passed, two model checks skipped, seven mocked provider tests and typecheck passed. Live OAuth, series edits, provider reminders, full conversational editing and restart acceptance remain unverified or incomplete.

## Calendar follow-up from 70a7d31

New provider_windows and calendar_owners tables and a calendar_sync owner column isolate private provider reads and retries by authenticated identity. Existing unclaimed jobs default to demo and require ownership review before production migration. Shared CRM appointments remain visible. Calendar polling stays mounted during assistant use. Added follow-up fields, provider pop-up settings, next meeting, reminder actions, outcome confirmation and next-meeting deferral. Verified 53 backend passes, two model skips, seven mocked transport passes and typecheck. Back up SQLite before rollout. Restore the matching backup when reverting because the outbox shape changed. Live Google access remains unverified.

## Provider and integration checks after b4a7291

Use the expanded schedule for seven-day browsing and quick creation. The inline week exposes organizer edits of recurring titles and locations with provider revision checks. Use Google for recurrence patterns. Set popup minutes on synced appointments for provider delivery when the app is closed. Browser alerts require an open workspace. The nine mocked calendar tests cover preconditions and popup payloads. No GOOGLE_CLIENT_ID was configured, so real sign-in, provider writes and background delivery were not exercised. No Google data was changed. The full local backend run passed 57 tests with models enabled. Browser acceptance is reproducible after npm run build via python tests/run_workspace.py with Chrome installed. It binds a temporary loopback server with disposable records and blocks third-party requests.

## Acceptance follow-up from edc46aa

Series parent edits now include time and single RRULE changes with preserved exceptions. Multiple rules and advanced formats remain in Google. Reminder delivery claims expire after 90 seconds. The additive reminder_actions table records actions by principal. Review local field edits via e.g. Change the location of my next meeting to North Office. Backend recovery and approval checks passed and 10 mocked provider tests passed.
