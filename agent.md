You are a senior full-stack engineer. Build a very simple production-ready system for counting **bus arrival headcount** at a factory, with a basic **admin dashboard** and **Excel (CSV) export**.

High-level business goal
------------------------
- We only care about: **“How many people arrived at the factory on each bus trip?”**
- We do NOT need to know who the employees are.
- The system must:
  - Use **fixed printed QR codes** stuck inside each bus.
  - Use **employees' phones** to scan that QR when the bus arrives at the factory.
  - Use **GPS** to ensure the scan happens inside a specific factory area (geofence).
  - Record **anonymous check-in events**.
  - Provide a simple **admin web page** to:
    - View arrival counts per bus trip.
    - Optionally see raw scan records for that day.
    - **Export data to Excel** (implemented as downloadable CSV files that open in Excel).

Technology constraints
----------------------
- Frontend:
  - **Plain HTML + CSS + Vanilla JavaScript** (no frameworks).
  - At least 2 pages:
    - `checkin.html` (for employees to scan in bus).
    - `admin.html` or `stats.html` (for admin to view & export).
- Backend: **Python** using **FastAPI**.
- Database: **SQLite** (file-based, e.g. `bus_headcount.db`). Use SQLAlchemy ORM.
- Timezone: assume **Asia/Kuala_Lumpur (UTC+8)** for all date/time logic.

Core functional requirements
----------------------------
1. Bus QR code concept
   - Each bus has a **fixed printed QR code** permanently attached inside the bus.
   - The QR code encodes a URL in this form:
     - `https://<your-domain-or-localhost>/checkin.html?bus_id=BUS_01`
   - `bus_id` is a short code identifying the bus (e.g. `BUS_01`, `BUS_02`, etc.).
   - We do NOT put any employee information inside the QR; it's only bus-specific.

2. Simple arrival-only flow
   - We only track **arrival at the factory** (no need to track boarding at bus stop).
   - When the bus reaches the factory and stops, the driver or HR asks employees:
     - “Before getting off, please scan the QR code inside the bus.”
   - Employee uses their own phone:
     1. Open camera / QR app → scan QR → opens `checkin.html?bus_id=BUS_01`.
     2. The webpage auto-requests location using `navigator.geolocation`.
     3. The page sends a POST request to the backend with:
        - `bus_id`
        - `gps_lat`, `gps_lng`, `gps_accuracy`
        - `device_token` (anonymous per-device identifier)
        - `scan_type` = `"arrival"` (fixed)

3. Geofence requirement (factory-only)
   - The backend must define a **single factory geofence**:
     - `FACTORY_LAT`, `FACTORY_LNG`, `FACTORY_RADIUS_METERS` (e.g. 100m).
   - Every scan must:
     - Be **within this radius** from the factory coordinates.
     - Otherwise, it's rejected as `out_of_factory`.
   - Use the **Haversine formula** to compute the distance between (gps_lat, gps_lng) and the factory lat/lng.

4. Time window per bus trip
   - Each bus may have **one or more trips per day** (e.g. Morning Shift, Night Shift).
   - For each bus trip we store:
     - `bus_id`
     - `date` (YYYY-MM-DD)
     - `trip_name` (e.g. `"Morning Shift"`)
     - `arrival_start_time` (e.g. `06:30`)
     - `arrival_end_time` (e.g. `08:00`)
   - When a scan comes in:
     1. Backend gets the current datetime in **Asia/Kuala_Lumpur**.
     2. It finds the **active BusTrip** where:
        - `bus_id` matches the incoming bus_id
        - `date` is today
        - `arrival_start_time <= now.time <= arrival_end_time`
     3. If no such trip exists, treat it as `invalid_time` and do not count it.

5. Anonymous but de-duplicated counting
   - We do not store any employee IDs, names, or emails.
   - To avoid one device scanning repeatedly and inflating the count:
     - The frontend generates or retrieves a **`device_token`**:
       - On first load of `checkin.html`, if no token in `localStorage`, generate a random UUID-like string.
       - Save it into `localStorage` and reuse for subsequent scans.
     - The backend logic:
       - For a given **(`device_token`, `bus_trip_id`)**, only allow **one successful `arrival` scan**.
       - If the same `device_token` tries to scan again for the same trip, respond with `status = "duplicate"` and do NOT increase the count.
   - This remains anonymous: `device_token` is **not** linked to any personal data.

Reporting & admin requirements
------------------------------
6. Admin data view (web page)
   - Provide an **admin HTML page** (e.g. `admin.html` or `stats.html`) that:
     - Has a **date selector** (default = today).
     - Shows a table of **summary data per bus trip**:
       - Bus ID (e.g. `BUS_01`)
       - Trip name (e.g. `Morning Shift`)
       - Date
       - Arrival time window (start–end)
       - Arrival count = number of successful arrival scans
     - Optional enhancement: when clicking a trip row, show a **second table** below with raw scan records for that trip (time, status, GPS approx).

7. Export to Excel (CSV)
   - Admin page must have buttons to **export data for a given date**:
     - Button A: “Export summary to Excel”
       - Downloads a CSV file with **summary per bus trip**.
     - Button B: “Export raw records to Excel”
       - Downloads a CSV file with **raw scan_records for that date**.
   - We don't need true `.xlsx` – a `.csv` file with `Content-Type: text/csv` is enough since Excel can open it.
   - File naming:
     - Summary: `bus_arrival_summary_YYYY-MM-DD.csv`
     - Raw: `bus_arrival_raw_YYYY-MM-DD.csv`

Data model / database schema
----------------------------
Use SQLAlchemy with SQLite (file `bus_headcount.db`).

Define at least these tables:

1. `buses`
   - `id` (Integer PK)
   - `bus_code` (String, unique, e.g. `"BUS_01"`)
   - `plate_no` (String, nullable)
   - `is_active` (Boolean, default True)

2. `bus_trips`
   - `id` (Integer PK)
   - `bus_id` (FK to `buses.id`)
   - `date` (Date)
   - `trip_name` (String)
   - `arrival_start_time` (Time)
   - `arrival_end_time` (Time)
   - `is_active` (Boolean, default True)

3. `scan_records`
   - `id` (Integer PK)
   - `bus_trip_id` (FK to `bus_trips.id`)
   - `scan_time` (DateTime, timezone-aware or local Asia/Kuala_Lumpur time)
   - `gps_lat` (Float)
   - `gps_lng` (Float)
   - `gps_accuracy` (Float, nullable)
   - `device_token` (String, nullable but recommended)
   - `status` (String, e.g. `"success"`, `"out_of_factory"`, `"invalid_time"`, `"duplicate"`)
   - `scan_type` (String, default `"arrival"`)

Backend design (FastAPI)
------------------------
Create a FastAPI application in `main.py` with:

Configuration:
- Use environment variables or a simple config section for:
  - `FACTORY_LAT`, `FACTORY_LNG`, `FACTORY_RADIUS_METERS`
- Use `pytz` or `zoneinfo` for timezone **Asia/Kuala_Lumpur**.
- Initialize SQLite with SQLAlchemy and create tables if they don't exist.

Endpoints:

1. `POST /api/checkin`
   - Request body (JSON):
     - `bus_id`: string (like `"BUS_01"`)
     - `gps_lat`: float
     - `gps_lng`: float
     - `accuracy`: float (optional)
     - `device_token`: string (optional but recommended)
     - `scan_type`: string (optional, default `"arrival"`)
   - Steps:
     1. Validate input with Pydantic.
     2. Get current datetime `now` in Asia/Kuala_Lumpur.
     3. Look up the bus by `bus_code = bus_id`, ensure `is_active=True`.
     4. Find the active `BusTrip` for:
        - this bus
        - `date = now.date()`
        - `arrival_start_time <= now.time() <= arrival_end_time`
        - `is_active=True`
        - If not found → return `{"status": "invalid_time", "message": "No active arrival trip for this bus at this time."}`.
     5. Compute distance between (gps_lat, gps_lng) and (FACTORY_LAT, FACTORY_LNG) using Haversine.
        - If distance > FACTORY_RADIUS_METERS → insert a `scan_records` row with status `"out_of_factory"` and return `{"status": "out_of_factory", "message": "You are not inside factory area."}`.
     6. If `device_token` is provided:
        - Check if there is already a `scan_records` row with:
          - same `bus_trip_id`
          - same `device_token`
          - `status="success"`
        - If yes, return `{"status": "duplicate", "message": "This device has already been counted for this trip."}` without inserting a new success record.
     7. Otherwise:
        - Insert a new `scan_records` row with:
          - `bus_trip_id`
          - `scan_time = now`
          - `gps_lat`, `gps_lng`, `gps_accuracy`
          - `device_token`
          - `scan_type="arrival"`
          - `status="success"`
        - After insertion, compute current arrival count for that `bus_trip_id` where status="success".
        - Return:
          ```json
          {
            "status": "success",
            "message": "Arrival recorded.",
            "bus_trip_id": ...,
            "arrival_count": ...
          }
          ```

2. `GET /api/stats`
   - For admin summary view.
   - Query parameters:
     - `date` (optional, `YYYY-MM-DD`; if omitted, default to today in Asia/Kuala_Lumpur).
   - Logic:
     1. Parse the date.
     2. Query all `bus_trips` for that date (`is_active=True`).
     3. For each trip, count `scan_records` where:
        - `bus_trip_id` matches
        - `status = "success"`
        - `scan_type = "arrival"`
     4. Return JSON array:
        ```json
        [
          {
            "bus_trip_id": 1,
            "bus_id": "BUS_01",
            "date": "2025-12-01",
            "trip_name": "Morning Shift",
            "arrival_start_time": "06:30",
            "arrival_end_time": "08:00",
            "arrival_count": 37
          },
          ...
        ]
        ```

3. `GET /api/scan-records`
   - For optional detailed/raw view.
   - Query parameters:
     - `date` (optional, `YYYY-MM-DD`; default = today).
     - (Optional) `bus_id` and/or `bus_trip_id` to filter further.
   - Returns a JSON list with fields at least:
     - `id`, `bus_trip_id`, `bus_id`, `scan_time`, `status`, `scan_type`, `gps_lat`, `gps_lng`, `gps_accuracy`, `device_token` (or masked if needed).

4. `GET /api/export/summary`
   - For **“Export summary to Excel”** (CSV).
   - Query parameters:
     - `date` (required, `YYYY-MM-DD`).
   - Logic:
     1. Same aggregation as `/api/stats`.
     2. Build a CSV string with headers, e.g.:
        - `date,bus_id,trip_name,arrival_start_time,arrival_end_time,arrival_count`
     3. Return a `Response` with:
        - `media_type="text/csv"`
        - `Content-Disposition: attachment; filename="bus_arrival_summary_YYYY-MM-DD.csv"`

5. `GET /api/export/raw`
   - For **“Export raw to Excel”** (CSV).
   - Query parameters:
     - `date` (required, `YYYY-MM-DD`).
     - (Optional) `bus_id` / `bus_trip_id` to narrow down.
   - Logic:
     1. Query `scan_records` joined with `bus_trips` and `buses` for that date.
     2. Build a CSV with headers, e.g.:
        - `date,bus_id,trip_name,scan_time,status,scan_type,gps_lat,gps_lng,gps_accuracy,device_token`
     3. Return as downloadable CSV with:
        - `Content-Disposition: attachment; filename="bus_arrival_raw_YYYY-MM-DD.csv"`

6. `GET /health`
   - Simple health check endpoint returning `{"status": "ok"}`.

CORS
----
- Enable CORS so that `checkin.html` and `admin.html` can call the FastAPI endpoints.
- If all files served from same origin, this is simple; still safe to allow localhost origins.

Frontend design (HTML + JS)
---------------------------
Create at least these static pages:

1. `checkin.html` – used when scanning QR inside the bus

   Requirements:
   - Loaded as `checkin.html?bus_id=BUS_01`.
   - On page load:
     1. Read `bus_id` from `window.location.search` via `URLSearchParams`.
     2. If missing, show an error UI.
     3. Ensure a `device_token` exists in `localStorage`:
        - If not, generate a random token (using `crypto.getRandomValues`) and store it.
     4. Show:
        - Title: "Bus Arrival Check-in"
        - Display `bus_id`
        - A message area
        - A large button "Check In Now"
   - When clicking "Check In Now":
     1. Call `navigator.geolocation.getCurrentPosition(successCallback, errorCallback, options)` with a timeout and `enableHighAccuracy: true` if possible.
     2. On success, POST to `/api/checkin` with:
        - `bus_id`, `gps_lat`, `gps_lng`, `accuracy`, `device_token`, `scan_type: "arrival"`.
     3. Handle responses:
        - `success`: show green message and optionally arrival_count.
        - `duplicate`: show info "You have already checked in for this bus trip."
        - `out_of_factory`: show error.
        - `invalid_time`: show error about time window.
        - Network errors: generic error.
   - UI must be mobile-friendly with simple responsive CSS.

2. `admin.html` (or `stats.html`) – admin dashboard & export

   Requirements:
   - Contains:
     - A date input `<input type="date">` defaulted to today in local browser time.
     - A button "Load Summary".
     - A summary table:
       - Columns: `Bus ID`, `Trip Name`, `Date`, `Arrival Window`, `Arrival Count`.
     - Two export buttons:
       - "Export summary to Excel (CSV)" → calls `/api/export/summary?date=YYYY-MM-DD` and triggers a file download.
       - "Export raw records to Excel (CSV)" → calls `/api/export/raw?date=YYYY-MM-DD` and triggers a file download.
   - JS logic:
     - On "Load Summary" click:
       1. Read date value.
       2. Call `GET /api/stats?date=YYYY-MM-DD`.
       3. Render the JSON into the table.
     - On "Export summary" click:
       1. Use `window.location` or `fetch`+blob to initiate download from `/api/export/summary?date=YYYY-MM-DD`.
     - On "Export raw" click:
       1. Similarly initiate download from `/api/export/raw?date=YYYY-MM-DD`.
   - Optional enhancement:
     - When a summary row is clicked, call `/api/scan-records` with that `bus_trip_id` and show raw rows in a secondary table below (scan_time, status, gps approx).

Non-functional requirements
---------------------------
- Write clean, commented code:
  - Explain Haversine distance helper.
  - Explain `device_token` generation & usage.
  - Explain the time-window check and geofence check.
- Use a `requirements.txt` including at least:
  - `fastapi`
  - `uvicorn`
  - `sqlalchemy`
  - `pydantic`
  - `python-dateutil` and/or `pytz` / `tzdata`
- Provide a `README.md` that explains:
  - How to install dependencies: `pip install -r requirements.txt`
  - How to run the server: `uvicorn main:app --reload`
  - How to configure factory geofence (env vars or config).
  - How to use:
    - Print QR with `checkin.html?bus_id=BUS_XX`
    - Employees scanning for arrival
    - Admin using `admin.html` to view summary and export CSV for Excel.

Deliverables
------------
Generate:
1. `main.py` with FastAPI app, models, DB setup, distance function, and endpoints.
2. (Optional) `models.py` and/or `database.py` if you prefer splitting.
3. `checkin.html` with inline or separate JS/CSS.
4. `admin.html` (or `stats.html`) implementing admin view & export buttons.
5. `requirements.txt`.
6. `README.md`.

The code must be complete and ready to run so I can:
- `pip install -r requirements.txt`
- `uvicorn main:app:app --reload` (or similar)
- Open `checkin.html?bus_id=BUS_01` on mobile and `admin.html` on desktop and test the full flow, including CSV export that opens in Excel.
