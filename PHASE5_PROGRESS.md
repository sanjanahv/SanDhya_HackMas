# Client and property management

## Implementation

Client profile includes explicit location, area, feature and budget preferences,
revision-checked saves, property suggestions and a recorded activity timeline.
Suggestions use available inventory and verified feature reviews. Missing prices
and feature coverage are disclosed. Budget never silently passes a price filter.

Exact normalized names, email and phone numbers flag possible duplicates during
profile review and saves. Records are never automatically merged.

Photo library includes selection of up to 50 photos, per-photo preview, spatial
warnings and atomic confirmed property linking. Original image data, coordinates
and earlier links are preserved. Geographic history supports individual recovery.

Existing client contact details, notes, meeting history, outcome controls,
follow-up reminders and property comparison remain available.

## Storage and recovery

Additive client_preferences and client_preference_history tables hold versioned
preferences and their history. Existing CRM records remain unchanged by preference
edits. Batch associations use existing geo_history and revision checks. Back up
the database before rollout. Prior code can ignore the additive preference tables.

## Validation

79 backend tests passed, including preference stale writes, missing price coverage,
empty contact handling, duplicate detection and batch linking previews and stale
revisions. Frontend typecheck and production build passed. Browser acceptance
passed including a saved budget preference and missing-price explanation, eleven
viewport checks and zero automated WCAG findings in ten inspected states. One
attempt timed out on the existing demo-login click before the feature, then the
unchanged sequential rerun passed. The batch UI is typechecked; its transaction
is backend-tested, but the batch confirmation flow has not been browser-tested.

## Limitations

Legacy interactions without stored history cannot be reconstructed. Recommendations
are explainable filters over recorded facts and require human review. Duplicate
warnings are possible matches, not identity verification. Preference edits require
the deployment's existing CRM write scope. No new role hierarchy is introduced.
