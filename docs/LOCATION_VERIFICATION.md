# Location verification and rollback

## Choosing a location when uploading

**Auto update location** starts off for each new upload. Use **Add photograph** or **Upload folder** and choose one mode for that batch.

- **On** shows a device preview straight away. Use **Refresh location** to check it again. **Save & index** takes a separate fresh reading for the entire batch. It sets the display pin and records the time and available accuracy separately from original camera GPS. Allow location in both browser and device settings. If a fix fails, retry or switch off the toggle. Camera permission is independent.
- A local OpenStreetMap place point within 1 km can supply an approximate **Near** label when the address is blank. Without coverage the upload retains the device coordinates and a generic label. Enter a known address for a more precise description. No online address lookup is required.
- **Off** is for uploading later. Enter each address or locality as text. To set the map position, enter latitude and longitude in decimal degrees, select a point on the map or use the selected site's recorded pin. Without a manual pin, the app keeps the embedded photo GPS when present. An address alone cannot create coordinates. A photo without coordinates remains off the map.

Review any warnings before saving. A new attempt in automatic mode requests a fresh reading. The original file stays intact. Neither the upload point nor a manual pin establishes property ownership or verifies where a picture was taken.

## Finding uploaded photographs

Choose a client from the list or click **Add new client**, enter the full name and contact number and assign the property or select **No confirmed parcel**. The landmark is optional. **View extracted features** opens the last indexed photo for inspection. Speak a description of a visible feature in **Voice search**, review the transcript and send the question. The image model can miss or misidentify features.

Once indexing finishes, check the library total in the upload summary. The newest photo appears first in **Plot photos**. If the library cannot refresh, use **Refresh photo library**. Uploading the same bytes twice counts once. Search uses the saved image features immediately without retraining. Use the microphone to describe a visible object or ask how many photos are indexed. Review the returned photo, particularly when an object is small or partially hidden.

After building, run `node tests/upload_location.mjs` for the isolated upload checks. For the voice and count checks, append the path to a private offline demo folder and a detector label present in exactly one JPEG. The test reads that demo, copies the other photos to a disposable database, uploads the held-out image and compares the rendered results with stored vectors. It simulates a browser speech transcript. Keep the test copies in `tmp` and screenshots in `renders` private.

## Evidence hierarchy

A capture records a photographer position. A property pin is an attributed point. A boundary is a shape. A display marker is a cartographic choice. A listing estimate may locate only a neighbourhood. Every observation retains its source, reference, WGS84 coordinates and reported accuracy when present. Read versions live on the enclosing record. The original file, EXIF, listing reference, history and separate device fix remain available. Neither a browser fix nor human confirmation confers independent verification.

Run `python scripts/geo_audit.py` from the repository with the authorized private assets present. It checks the ignored baseline at tmp/phase4-inventory.json and writes the per-item report and footer crops under tmp/geo-private. Treat these, preview databases, logs, renders and history as private. The audit is specific to this source archive. It requires a checkpointed database. Do not overwrite the baseline to silence a mismatch.

## Audit outcome

Of 100 photographs, all 100 were approximate listing locations. Zero had original EXIF GPS, original capture timestamps, independently verified coordinates, independently verified pictured parcels or verified locality-only outcomes. Zero were classified as conflicting or completely without evidence. All 100 still need independent review. No recorded point fell inside a current parcel. No exact or perceptual duplicate candidates were flagged by the audit. There were 83 distinct points and 13 repeated point groups. Repeated estimates may reflect listing-level geocoding. Road placement is unknown without appropriate road evidence. A prior generated footer cannot establish capture date, GPS or ownership.

All 96 parcel outlines matched the supplied auction KMZ and passed geometry and interior-marker checks. None was independently certified. No overlap above the audit threshold of 0.01 m² and no duplicate property points were detected. 62 differed from recorded area by over 10%. This warrants checking the original documents, dimensions and a survey. No automatic correction or inferred crosswalk is justified.

## Review procedure

1. In Map tools open Photos and filter unassigned, suggested, confirmed, conflicting, independently verified or rejected relationships. Examine the original, site number, capture metadata, listing evidence and viewing direction. A point inside an outline may be a camera facing away from the subject.
2. Choose the relevant site and suggest, confirm or reject one link at a time. Add evidence notes. Review warnings and confirm the revision. Multiple subjects are allowed. Recheck photos individually when a property is moved.
3. In Parcel inspect the source and area. Correct the pin by dragging, clicking, entering coordinates or choosing a local search result. Draw a boundary, edit vertices, or import a single WGS84 GeoJSON geometry or Feature. Click to append, drag to move, right-click to remove or use Remove last. Undo and redo operate on the draft. Review change distance, linked counts and warnings before saving.
4. Revision history offers restoration with another confirmation. Regenerate the local footer by opening Preview footer. The private geo-exports directory inside FLOW_DATA contains revision-specific derivatives. Feature extraction uses the original photo. If source GPS is absent, the new estimate footer omits precise coordinates and artificial dates. A footer may also show a separate verified property position only when the evidence registry confirms both the photo link and that property's pin at their current revisions. Neither establishes where the camera stood. The old demonstration copy remains separately accessible.

## Optional independent evidence

Only an operator with a reviewed external source should set FLOW_REVIEWED_EVIDENCE to an access-controlled local JSON array outside version control. No registry is enabled for this dataset. Each object requires kind (site or photo), exact id, integer spatial revision, role, reference, authority, method and timezone-aware verifiedAt. For pin, capture or display supply the exact lat and lon. For boundary supply a matching GeoJSON boundary. For link supply site and an already confirmed link. Invalid, duplicate, future-dated or mismatched evidence cannot confer a badge. Revisions invalidate the old attestation. Removing the setting removes the overlay. This file is a trust boundary. The software checks correspondence and cannot validate the issuer's real-world claims. Do not enter synthetic test evidence in a live registry.

## Migration and recovery

- Stop writers. Keep originals and derived assets separate. Use the SQLite backup API to copy the database and copy the matching media tree to a fresh private directory on D. Record hashes, verify integrity and run the program with FLOW_DATA set to the copy. Never point tests at a permanent database.
- Read state and preview a change. Confirm one test correction. Inspect the new geo_history row, restore the prior revision and compare all business rows and source hashes. Run `python scripts/geo_acceptance.py` for an isolated exercise using generated files. No bulk migration is run. Only authorized confirmed edits append revisions.
- For a single error use Revision history. For a deployment rollback stop writes, preserve the new database including history, restore a consistent backup and corresponding media to a new directory, verify integrity and repoint FLOW_DATA. Reconcile later legitimate edits before switching. Older code ignores this history and cannot display its corrections. Never discard the only copy of a post-migration database.
