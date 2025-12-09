# 🚌 Bus Arrival Headcount Tracking System

A production-ready system for counting bus arrival headcount at a factory using QR codes and GPS geofencing.

## 🌐 Online Access

| Page | URL |
|------|-----|
| Admin Page | https://bus.li-wei.net/static/admin.html |
| Check-in Page | https://bus.li-wei.net/static/checkin.html?bus_id=BUS_01 |

## Features

- **QR Code Check-in**: Employees scan a fixed QR code inside the bus when arriving at the factory
- **GPS Geofencing**: Ensures scans only count when inside the factory area
- **GPS Pre-warm**: Location acquired immediately when page loads for faster check-in
- **Anonymous Counting**: Uses device tokens for de-duplication without tracking personal data
- **Time Window Validation**: Scans only count during designated arrival windows
- **Admin Dashboard**: View arrival counts, manage buses, generate QR codes
- **Excel Export**: Download data as CSV files (compatible with Excel)
- **API Pagination**: Efficient data retrieval for large datasets

## Project Structure

```
QR_tracking/
├── app/                     # 📦 Main application package
│   ├── main.py              # FastAPI app entry point
│   ├── config.py            # Configuration (env vars, constants)
│   ├── database.py          # SQLAlchemy engine/session
│   ├── dependencies.py      # FastAPI dependencies (get_db, auth)
│   │
│   ├── models/              # ORM Models
│   │   ├── bus.py
│   │   ├── trip.py
│   │   └── scan_record.py
│   │
│   ├── schemas/             # Pydantic Schemas
│   │   ├── checkin.py
│   │   ├── bus.py
│   │   ├── trip.py
│   │   ├── stats.py
│   │   └── qr.py
│   │
│   ├── routers/             # API Endpoints
│   │   ├── health.py        # /health, /api/admin/config
│   │   ├── checkin.py       # /api/checkin
│   │   ├── stats.py         # /api/stats, /api/scan-records
│   │   ├── buses.py         # /api/buses CRUD
│   │   ├── trips.py         # /api/bus-trips CRUD
│   │   ├── exports.py       # /api/export/*
│   │   └── qr_state.py      # /api/admin/qr-state
│   │
│   └── utils/               # Helper functions
│       ├── geo.py           # haversine_distance
│       ├── time.py          # get_current_time
│       └── files.py         # file operations
│
├── static/                  # Frontend files
│   ├── admin.html           # Admin dashboard
│   ├── checkin.html         # Mobile check-in page
│   └── qrious.min.js        # QR code library
│
├── requirements.txt         # Python dependencies
├── supabase_schema.sql      # Database schema for Supabase
├── .env.example             # Environment variables template
├── START_FIXED_URL.bat      # One-click start script (Windows)
└── README.md                # This file
```

---

## 🚀 Quick Start (Local Deployment + Custom Domain)

### Prerequisites
- Python 3.10+
- Windows 10/11
- Cloudflare account (with domain configured)

---

### Step 1: Install Dependencies

```powershell
cd C:\Users\tanli\Desktop\Jabil\QR_tracking
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

---

### Step 2: Install Cloudflare Tunnel

```powershell
winget install Cloudflare.cloudflared
```

> ⚠️ After installation, **restart PowerShell** so PATH takes effect

---

### Step 3: Configure Cloudflare Tunnel (first time only)

#### 3.1 Log in to Cloudflare
```powershell
cloudflared tunnel login
```
The browser will open automatically; choose your domain to authorize.

#### 3.2 Create a Named Tunnel
```powershell
cloudflared tunnel create bus_tracking
```

#### 3.3 Configure DNS Routing
```powershell
cloudflared tunnel route dns bus_tracking bus.your-domain.com
```

#### 3.4 Configure Routing in Cloudflare Dashboard
1. Log in to [Cloudflare Zero Trust](https://one.dash.cloudflare.com)
2. Go to **Networks** → **Tunnels**
3. Click the `bus_tracking` tunnel
4. Under **Public Hostname**, add:
   - **Subdomain**: `bus`
   - **Domain**: `your-domain.com`
   - **Service**: `http://localhost:8000` ⚠️ Use **http**, not https

---

### Step 4: Configure the Database

#### Option A: Use SQLite (local development, no configuration)
The system uses SQLite by default; no additional configuration is required.

#### Option B: Use Supabase PostgreSQL (production)
1. Create a [Supabase](https://supabase.com) project
2. Run `supabase_schema.sql` in the SQL Editor
3. Copy `.env.example` to `.env`
4. Fill in the database connection string

---

### Step 5: Configure Factory Location

Edit the `.env` file (or set environment variables):

```env
FACTORY_LAT=your_factory_latitude
FACTORY_LNG=your_factory_longitude
FACTORY_RADIUS_METERS=100
```

> 💡 Right-click your factory location in Google Maps to get the coordinates

---

### Step 6: Start the System

**Method 1: Use one-click start script (recommended)**

Double-click `START_FIXED_URL.bat`

**Method 2: Start manually (two terminals)**

**Terminal 1 - Start the server:**
```powershell
cd C:\Users\tanli\Desktop\Jabil\QR_tracking
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Terminal 2 - Start Cloudflare Tunnel:**
```powershell
cloudflared tunnel run bus_tracking
```

---

### Step 7: Access the System

| Page | Local URL | Public URL (fixed domain) |
|------|----------|---------------------|
| Admin Page | http://localhost:8000/static/admin.html | https://bus.your-domain.com/static/admin.html |
| Check-in Page | http://localhost:8000/static/checkin.html?bus_id=BUS_01 | https://bus.your-domain.com/static/checkin.html?bus_id=BUS_01 |

> ✅ Once using the custom domain, the URL stays fixed and you don't need to regenerate QR codes!

---

## 📱 Usage Guide

### Administrator Actions

#### 1. Add Buses
1. Open the admin page
2. In the **Bus Management** section, click **➕ Add New Bus**
3. Enter the bus code (e.g. `BUS_01`) and plate number
4. Click **Add Bus**

#### 2. Generate QR Codes
1. In the **QR Code Generator** section
2. Enter the **Server URL** (use the Cloudflare public URL)
3. Click **Generate All** to generate QR codes for all buses
4. Click **Download** under each QR code to download the image
5. Print them and place them inside the bus

#### 3. Initialize Trip Data
1. Click **Init Demo Data** to create today's trips
2. Or manually add trips in the database

#### 4. View Reports
1. Select a date
2. Click **Load Summary** to view statistics
3. Click any row to view detailed scan records

#### 5. Export Data
- **Export Summary (CSV)**: Export trip summaries
- **Export Raw Records (CSV)**: Export raw scan records

### Employee Actions

1. When the bus arrives at the factory, scan the QR code inside the bus with your phone
2. The page will open automatically; tap **Check In Now**
3. Allow location access
4. When you see ✅ **Check-in Successful**, the check-in is complete

---

## 🔧 API Endpoints

| Endpoint | Method | Description |
|------|------|------|
| `/api/checkin` | POST | Employee check-in |
| `/api/stats` | GET | Get trip statistics |
| `/api/scan-records` | GET | Get scan records (with pagination) |
| `/api/buses` | GET | Get all buses |
| `/api/buses` | POST | Add a bus |
| `/api/buses/{id}` | PUT | Update a bus |
| `/api/buses/{id}` | DELETE | Delete a bus |
| `/api/bus-trips` | GET | Get all trips |
| `/api/bus-trips` | POST | Create a trip |
| `/api/export/summary` | GET | Export summary CSV |
| `/api/export/raw` | GET | Export raw records CSV |
| `/api/bus-trips/admin/init-demo-data` | POST | Initialize demo data |
| `/api/admin/config` | GET | View configuration |
| `/api/admin/qr-state` | GET/POST | QR generator state |
| `/health` | GET | Health check |

---

## 🗄️ Database Schema

### `buses` table
| Field | Type | Description |
|------|------|------|
| id | Integer | Primary key |
| bus_code | String | Bus code (e.g. BUS_01) |
| plate_no | String | License plate number (optional) |
| is_active | Boolean | Whether the bus is active |

### `bus_trips` table
| Field | Type | Description |
|------|------|------|
| id | Integer | Primary key |
| bus_id | Integer | Related bus |
| date | Date | Date |
| trip_name | String | Trip name (e.g. Morning Shift) |
| arrival_start_time | Time | Arrival window start time |
| arrival_end_time | Time | Arrival window end time |
| is_active | Boolean | Whether the trip is active |

### `scan_records` table
| Field | Type | Description |
|------|------|------|
| id | Integer | Primary key |
| bus_trip_id | Integer | Related trip |
| scan_time | DateTime | Scan time |
| gps_lat | Float | GPS latitude |
| gps_lng | Float | GPS longitude |
| gps_accuracy | Float | GPS accuracy (meters) |
| device_token | String | Anonymous device identifier |
| status | String | Status: success/duplicate/out_of_factory/invalid_time |
| scan_type | String | Type: arrival |

---

## ⚙️ Configuration Options

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | Database connection string | `sqlite:///./bus_headcount.db` |
| `FACTORY_LAT` | Factory latitude | `3.1234` |
| `FACTORY_LNG` | Factory longitude | `101.5678` |
| `FACTORY_RADIUS_METERS` | Geofence radius | `100` |
| `TIMEZONE` | Timezone for timestamps | `Asia/Kuala_Lumpur` |
| `API_SECRET_KEY` | Optional API key for admin endpoints | None |
| `ALLOWED_ORIGINS` | CORS allowed origins | `*` |
| `LOG_LEVEL` | Logging level | `INFO` |

---

## ⚙️ How It Works

### 1. Device Token (Anonymous De-duplication)
- Each phone generates a unique random token stored in the browser
- The same device can only check in once per trip
- No personal information is collected

### 2. GPS Geofencing
- Uses the **Haversine formula** to calculate distance
- Check-in only succeeds within the factory radius

### 3. GPS Pre-warm
- GPS acquisition starts immediately when the page loads
- Position is cached for 30 seconds
- Reduces check-in time significantly

### 4. Time Window Validation
- Each trip has a configured arrival time window
- Scans outside the window are rejected

---

## ⚠️ Notes

### Cloudflare Named Tunnel (recommended)
- Uses custom domain so the URL is fixed
- Configure once; afterwards just run `cloudflared tunnel run bus_tracking`
- No need to regenerate QR codes

### GPS Positioning
- Requires HTTPS to access GPS (Cloudflare provides this automatically)
- Employees must allow the browser to access location
- Indoor GPS may be inaccurate

### Data Security
- For production, use Supabase or another cloud database
- Set `API_SECRET_KEY` to protect admin endpoints
- Configure `ALLOWED_ORIGINS` to restrict CORS

---

## 🔄 Common Commands

```powershell
# Start server (modular app)
cd C:\Users\tanli\Desktop\Jabil\QR_tracking
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# Start Cloudflare Named Tunnel (fixed domain)
cloudflared tunnel run bus_tracking

# Install dependencies
pip install -r requirements.txt

# Check tunnel status
cloudflared tunnel list
```

---

## 📞 Troubleshooting

| Issue | Solution |
|------|----------|
| GPS cannot be obtained | Make sure you use HTTPS and allow location access |
| Check-in shows "out_of_factory" | Check that the factory coordinates are configured correctly |
| Check-in shows "invalid_time" | Check the trip time window settings |
| Tunnel URL is not reachable | Check whether the server is running |
| Database connection failed | Check `DATABASE_URL` in `.env` |
| Module not found error | Make sure you're using `app.main:app` not `main:app` |

---

## 📄 License

MIT License
