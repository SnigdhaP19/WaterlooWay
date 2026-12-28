# WaterlooWay

Routes that know what is closed right now, for people who walk, drive, or take the bus in Waterloo, Ontario.

**Track:** Smart Transportation (with an Accessibility angle)

## The problem

Construction and closures change faster than navigation apps update, and the effects on bus riders and pedestrians are the hardest to see. When a road closes, a rider has no easy way to find out which bus routes are affected, where to get back on, or how far the walk is.

## What it does

- **Walk or drive routing** on a map of the City of Waterloo built from OpenStreetMap.
- **Closure reporting.** Click the map to report a closure (construction, road closed, sidewalk closed, snow or ice). Each closure has a blocked radius, a source label, and an expiry time, so temporary hazards disappear on their own.
- **Instant detours.** Routes recalculate around active closures. The page shows the usual route as a gray dashed line, the detour in blue, and the extra distance and time.
- **Bus impact.** Using Grand River Transit's open GTFS data, the app finds which bus routes run through a closure and the last working stop before it and first working stop after it.
- **Walking bypass.** It draws the walk between those two stops with a time label, plus the walking time from the closure itself to the next working stop, so a rider knows where to rejoin the bus.
- **Sidewalk preference.** Walking routes favour sidewalks over informal paths, parking aisles, and driveways.
- **Demo data.** On startup, closures from `demo_closures.json` are loaded if there are no active closures.

## How it works

1. OSMnx downloads Waterloo's walking and driving networks from OpenStreetMap and saves them as graphs.
2. A Flask backend finds the shortest route with NetworkX, hiding any edges near an active closure.
3. For buses, `transit.py` loads GRT's routes, shapes, and stops, tests each route line against the closure circles, and picks the stops on either side. The walking router then finds the bypass.
4. A Leaflet page draws everything and lets people report closures.

**Stack:** Python, Flask, OSMnx, NetworkX, pandas, NumPy, Leaflet, OpenStreetMap, GRT GTFS.

## Run it locally

1. Clone the repo and create a virtual environment:
   ```
   python -m venv venv
   venv\Scripts\activate          (Windows)
   source venv/bin/activate       (Mac/Linux)
   pip install -r requirements.txt
   ```
2. Download the map data (a few minutes each):
   ```
   python download_data.py
   python download_drive.py
   ```
3. Download the **Bus** static feed from the GRT page at https://webapps.regionofwaterloo.ca/api/grt-routes/ and extract the `.txt` files into a folder named `gtfs` in the project root.
4. Start the app and open http://127.0.0.1:5000:
   ```
   python app.py
   ```
   The first start takes a little while because it loads two maps and the bus data.

The map files and `gtfs` folder are not stored in this repo because of their size, so steps 2 and 3 are needed.

## Using the app

- **Plan route:** click a start point, then a destination. Choose Drive or bus, or Walk.
- **Report closure:** switch modes, pick a type and radius, and click where the path is blocked. The route and bus layer update immediately.
> **Note:** A search bar isn't included yet due to technical difficulties—just click directly on the map to set your points.

## Privacy

Reports store only a location, type, radius, source, and times. There are no accounts and no photos.

## Known limits

- Walking paths depend on how OpenStreetMap is tagged. The sidewalk preference helps, but a few routes still use informal paths.
- Bus data is scheduled data, not live. The app does not know about detours that GRT has not published in its feed, and it does not check bus times.
- Drive times use a flat 35 km/h, so they run slower than Google Maps (in one test, 8 minutes against Google's 6, with a similar detour shape).
- Closures are circles around a clicked point, not exact road geometry.
- The demo closure is an illustration, not an official City of Waterloo closure.
- ION light rail is not included, and the map covers the City of Waterloo only.

## Next steps

- Import the City of Waterloo's published closure data automatically, so residents only fill in gaps such as ice and snow.
- Use each road's real speed limit for drive times.
- Photo reports with automatic face and plate blurring.
- Address search, and a hosted version.

## Data and credits

Map data © OpenStreetMap contributors. Transit data from Grand River Transit, used under the Region of Waterloo's Open Data Licence.