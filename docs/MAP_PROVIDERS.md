# Map providers and data handling

## Local assets

| Source | Use and limitations |
| --- | --- |
| [BDA auction map](https://eauctions.bdakarnataka.in/map) and the existing bda.kmz | The archive is the comparison source for the existing parcel arrays. It provides auction outlines. Survey certification and redistribution rights were not established. No new government files are published. |
| Existing locator.json and DataMeet BBMP layer | Existing locality reference. Retain the original project's attribution and CC BY 4.0 notice. This layer cannot establish individual title boundaries. |
| Local manifest, original images, listing references and audit CSV | Evidence for listing estimates. Do not scrape listing sites or upload private photos. An estimate does not identify a photographed plot. No authorized new listing or cadastral crosswalk was available. |
| [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) | Partial snapshot of named features from the public Overpass interpreter. ODbL applies. Keep the credit visible and check database sharing obligations before redistributing an extract. This snapshot remains local. |

One public regional query requested named city features without customer data, coordinates of individual listings, photos or names from the CRM. The source reported 2026-12-30T21:24:28Z. The extract normalized to 11,772 features across 18 categories including 87 metro, 24 rail, 3,816 bus stops, 1,463 schools and 1,143 hospitals. Classes depend on OSM tags. Coverage is uneven and some features have multiple tags. Way and relation centres are bounding-box centres, not necessarily an entrance. Highway and restaurant coverage was not targeted. A miss means unavailable in the loaded data.

To provision a new authorized export use `python scripts/geo_landmarks.py <path-to-overpass.json>`. Choose a permitted bounded regional export with names, tags, node coordinates and centres for other objects, including the osm3s source timestamp. This offline command writes geo-data/landmarks.json atomically. Set FLOW_LANDMARKS to use another local array containing name, category, lat, lon, source and timestamp. Optional fields include aliases, method and reference. Use distinct category values such as metro, school, hospital, highway and bus_stop. Replacing the file refreshes the index on the next read. The application does not poll Overpass or retry remote lookups.

## Offline area searches

For a Bengaluru area search, the preview has a separate local [OpenStreetMap](https://www.openstreetmap.org/copyright) place export from 2026-12-31 08:48 UTC. It includes 1,787 named nodes across suburbs, neighbourhoods, quarters, localities, villages, hamlets, towns and cities. This extract is ignored by Git. To use another permitted region, save an Overpass JSON export of named place nodes with coordinates, tags and the source timestamp in `geo-data/areas.json`, or set `FLOW_AREAS` to its path. The application reads it offline. Keep OpenStreetMap attribution and follow ODbL obligations when distributing data.

“In” filters by recorded listing location. “Near” measures straight-line distances from a mapped locality point when available. If the locality only exists in the CRM, the search can use the mean of recorded pins and labels that estimate. Neither reference establishes neighbourhood boundaries. The default radius is 2 km unless configured otherwise. When no plots fall inside the default radius, a separately labelled closest alternative may be offered. An explicit distance is always a limit. Unknown names may produce spelling suggestions or a request to select a map point.

## Offline road searches

Road searches use a separate local file, `geo-data/roads.json`. The Bengaluru preview uses 11,600 named ways from an [OpenStreetMap](https://www.openstreetmap.org/copyright) Overpass export dated 2026-12-31 08:20 UTC. It covers primary, secondary, tertiary, trunk and motorway ways in a regional bounding box. Both the raw export and derived data stay outside Git. Keep ODbL attribution with any permitted redistribution.

To prepare another installation, obtain a permitted regional Overpass JSON export of named highway ways with `out geom;` and run `python geo_roads.py path/to/export.json` from the repository root. The converter refuses to overwrite an existing file. Set `FLOW_ROADS` to load an alternative converted file. The application uses local data without sending user searches to a provider.

Distances estimate straight-line separation between a property pin and the nearest mapped road segment. Multiple roads can share a name, and coverage and pin accuracy vary. The search groups same-name segments and checks whether distinct road names sharing an alias have connecting vertices. It asks for clarification on disconnected aliases. When an implicit proximity search has no results, the answer can identify the closest alternative outside the default radius. Explicit distance limits stay in force. An unidentified named road prompts for another name or a map point.

## Online services

- Existing satellite and transportation layers use Esri World Imagery and references. Preserve visible source credit and review current [Esri attribution guidance](https://developers.arcgis.com/documentation/mapping-apis-and-services/deployment/basemap-attribution/) and rights before public deployment. Ordinary browser tiles rendered in the desktop smoke test. No restricted tile cache or imagery is included in Git.
- Existing street tiles use OpenStreetMap. Follow the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/). No prefetch, offline harvesting or batch tile downloads. For offline work choose Boundary plan, which needs only the running local server. Online tile providers can infer the viewed area from tile requests.
- Local address search covers CRM labels and imported names. Remote geocoding is disabled, even if legacy credentials exist. A zero-result state prompts a manual choice. No [public Nominatim](https://operations.osmfoundation.org/policies/nominatim/) autocomplete or private address submission is used.
- The default visit view draws geodesic stop-to-stop legs. To opt into routing, an operator may provide FLOW_OSRM_DRIVING or FLOW_OSRM_WALKING pointing to an authorized [OSRM route API](https://project-osrm.org/docs/v5.24.0/api/) base URL. Use a server built with the corresponding profile. Support requires HTTPS or loopback HTTP. Never put credentials in a URL. No public demonstration endpoint is configured. After selecting a mode, the user must accept the coordinate-sharing prompt. Requests contain ordered coordinates. Unavailable, expired, malformed or timed-out responses leave the geographic order and straight-line legs available. No guessed travel time is displayed.
- Google Maps handoff uses a [directions URL](https://developers.google.com/maps/documentation/urls/get-started) only on explicit confirmation for up to five stops. The mapping application receives the coordinates. The handoff was not launched during verification. Valhalla and GraphHopper were considered as alternatives. Neither an additional routing stack nor a commercial subscription was needed for the tested local workflows.

No paid mapping, language, voice or geocoding calls were enabled during this work. Observed requests were for public data and ordinary existing map tiles. Provider invoices, commercial eligibility and future service availability were not independently verified.
