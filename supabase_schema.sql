-- ============================================
-- Bus Arrival Headcount Tracking System
-- Supabase Database Schema
-- ============================================
-- 
-- Instructions:
-- 1. Go to your Supabase project dashboard
-- 2. Navigate to SQL Editor
-- 3. Paste this entire script
-- 4. Click "Run" to execute
--
-- This will create all necessary tables for the
-- bus arrival headcount tracking system.
-- ============================================

-- Enable UUID extension (usually already enabled in Supabase)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================
-- Table: buses
-- ============================================
-- Represents each bus with a unique code.
-- The bus_code is used in QR codes for identification.

CREATE TABLE IF NOT EXISTS buses (
    id SERIAL PRIMARY KEY,
    bus_code VARCHAR(50) UNIQUE NOT NULL,  -- e.g., "BUS_01", "BUS_02"
    plate_no VARCHAR(50),                   -- License plate number (optional)
    is_active BOOLEAN DEFAULT TRUE
);

-- Index for faster lookups by bus_code
CREATE INDEX IF NOT EXISTS idx_buses_bus_code ON buses(bus_code);
CREATE INDEX IF NOT EXISTS idx_buses_is_active ON buses(is_active);

-- ============================================
-- Table: bus_trips
-- ============================================
-- Represents a specific bus trip on a specific date.
-- Each bus can have multiple trips per day (Morning Shift, Night Shift, etc.)

CREATE TABLE IF NOT EXISTS bus_trips (
    id SERIAL PRIMARY KEY,
    bus_id INTEGER NOT NULL REFERENCES buses(id) ON DELETE CASCADE,
    date DATE NOT NULL,                         -- The date of the trip
    trip_name VARCHAR(100) NOT NULL,            -- e.g., "Morning Shift", "Night Shift"
    arrival_start_time TIME NOT NULL,           -- Start of arrival window (e.g., 06:30)
    arrival_end_time TIME NOT NULL,             -- End of arrival window (e.g., 08:00)
    is_active BOOLEAN DEFAULT TRUE,
    
    -- Ensure unique trip per bus per date per name
    UNIQUE(bus_id, date, trip_name)
);

-- Indexes for faster queries
CREATE INDEX IF NOT EXISTS idx_bus_trips_bus_id ON bus_trips(bus_id);
CREATE INDEX IF NOT EXISTS idx_bus_trips_date ON bus_trips(date);
CREATE INDEX IF NOT EXISTS idx_bus_trips_is_active ON bus_trips(is_active);
CREATE INDEX IF NOT EXISTS idx_bus_trips_composite ON bus_trips(bus_id, date, is_active);

-- ============================================
-- Table: scan_records
-- ============================================
-- Records each scan attempt from an employee's device.
-- Uses device_token for anonymous de-duplication.

CREATE TABLE IF NOT EXISTS scan_records (
    id SERIAL PRIMARY KEY,
    bus_trip_id INTEGER NOT NULL REFERENCES bus_trips(id) ON DELETE CASCADE,
    scan_time TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    gps_lat DOUBLE PRECISION NOT NULL,          -- Latitude with high precision
    gps_lng DOUBLE PRECISION NOT NULL,          -- Longitude with high precision
    gps_accuracy DOUBLE PRECISION,              -- GPS accuracy in meters
    device_token VARCHAR(100),                  -- Anonymous device identifier
    status VARCHAR(50) NOT NULL,                -- success, duplicate, out_of_factory, invalid_time
    scan_type VARCHAR(50) DEFAULT 'arrival',    -- Currently only "arrival"
    
    -- Constraint to ensure valid status values
    CONSTRAINT valid_status CHECK (status IN ('success', 'duplicate', 'out_of_factory', 'invalid_time', 'error'))
);

-- Indexes for faster queries
CREATE INDEX IF NOT EXISTS idx_scan_records_bus_trip_id ON scan_records(bus_trip_id);
CREATE INDEX IF NOT EXISTS idx_scan_records_device_token ON scan_records(device_token);
CREATE INDEX IF NOT EXISTS idx_scan_records_status ON scan_records(status);
CREATE INDEX IF NOT EXISTS idx_scan_records_scan_time ON scan_records(scan_time);
CREATE INDEX IF NOT EXISTS idx_scan_records_composite ON scan_records(bus_trip_id, device_token, status);

-- ============================================
-- Table: factory_config
-- ============================================
-- Stores factory geofence configuration.
-- This allows updating the geofence without code changes.

CREATE TABLE IF NOT EXISTS factory_config (
    id SERIAL PRIMARY KEY,
    config_key VARCHAR(100) UNIQUE NOT NULL,
    config_value VARCHAR(255) NOT NULL,
    description TEXT,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Insert default factory configuration
INSERT INTO factory_config (config_key, config_value, description) VALUES
    ('FACTORY_LAT', '3.1234', 'Factory center latitude'),
    ('FACTORY_LNG', '101.5678', 'Factory center longitude'),
    ('FACTORY_RADIUS_METERS', '100', 'Geofence radius in meters'),
    ('TIMEZONE', 'Asia/Kuala_Lumpur', 'System timezone')
ON CONFLICT (config_key) DO NOTHING;

-- ============================================
-- Views for easier querying
-- ============================================

-- View: Trip summary with arrival counts
CREATE OR REPLACE VIEW v_trip_summary AS
SELECT 
    bt.id AS bus_trip_id,
    b.bus_code AS bus_id,
    bt.date AS trip_date,
    bt.trip_name,
    bt.arrival_start_time,
    bt.arrival_end_time,
    COUNT(CASE WHEN sr.status = 'success' AND sr.scan_type = 'arrival' THEN 1 END) AS arrival_count,
    bt.is_active
FROM bus_trips bt
JOIN buses b ON bt.bus_id = b.id
LEFT JOIN scan_records sr ON bt.id = sr.bus_trip_id
WHERE b.is_active = TRUE
GROUP BY bt.id, b.bus_code, bt.date, bt.trip_name, 
         bt.arrival_start_time, bt.arrival_end_time, bt.is_active
ORDER BY bt.date DESC, b.bus_code, bt.arrival_start_time;

-- View: Detailed scan records with bus info
CREATE OR REPLACE VIEW v_scan_records_detail AS
SELECT 
    sr.id,
    sr.bus_trip_id,
    b.bus_code AS bus_id,
    bt.trip_name,
    bt.date AS trip_date,
    sr.scan_time,
    sr.status,
    sr.scan_type,
    sr.gps_lat,
    sr.gps_lng,
    sr.gps_accuracy,
    LEFT(sr.device_token, 8) || '...' AS device_token_masked
FROM scan_records sr
JOIN bus_trips bt ON sr.bus_trip_id = bt.id
JOIN buses b ON bt.bus_id = b.id
ORDER BY sr.scan_time DESC;

-- ============================================
-- Functions
-- ============================================

-- Function: Get arrival count for a specific trip
CREATE OR REPLACE FUNCTION get_arrival_count(p_bus_trip_id INTEGER)
RETURNS INTEGER AS $$
BEGIN
    RETURN (
        SELECT COUNT(*)
        FROM scan_records
        WHERE bus_trip_id = p_bus_trip_id
          AND status = 'success'
          AND scan_type = 'arrival'
    );
END;
$$ LANGUAGE plpgsql;

-- Function: Check if device has already checked in for a trip
CREATE OR REPLACE FUNCTION has_device_checked_in(p_bus_trip_id INTEGER, p_device_token VARCHAR)
RETURNS BOOLEAN AS $$
BEGIN
    RETURN EXISTS (
        SELECT 1
        FROM scan_records
        WHERE bus_trip_id = p_bus_trip_id
          AND device_token = p_device_token
          AND status = 'success'
    );
END;
$$ LANGUAGE plpgsql;

-- Function: Calculate distance using Haversine formula (in meters)
CREATE OR REPLACE FUNCTION haversine_distance(
    lat1 DECIMAL, lng1 DECIMAL,
    lat2 DECIMAL, lng2 DECIMAL
)
RETURNS DECIMAL AS $$
DECLARE
    R DECIMAL := 6371000; -- Earth's radius in meters
    phi1 DECIMAL;
    phi2 DECIMAL;
    delta_phi DECIMAL;
    delta_lambda DECIMAL;
    a DECIMAL;
    c DECIMAL;
BEGIN
    phi1 := RADIANS(lat1);
    phi2 := RADIANS(lat2);
    delta_phi := RADIANS(lat2 - lat1);
    delta_lambda := RADIANS(lng2 - lng1);
    
    a := SIN(delta_phi / 2) * SIN(delta_phi / 2) +
         COS(phi1) * COS(phi2) *
         SIN(delta_lambda / 2) * SIN(delta_lambda / 2);
    c := 2 * ATAN2(SQRT(a), SQRT(1 - a));
    
    RETURN R * c;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- Row Level Security (RLS) - Optional
-- ============================================
-- Uncomment the following if you want to enable RLS
-- This requires setting up authentication in Supabase

-- ALTER TABLE buses ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE bus_trips ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE scan_records ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE factory_config ENABLE ROW LEVEL SECURITY;

-- Policy: Allow read access to all authenticated users
-- CREATE POLICY "Allow read access" ON buses FOR SELECT USING (true);
-- CREATE POLICY "Allow read access" ON bus_trips FOR SELECT USING (true);
-- CREATE POLICY "Allow read access" ON scan_records FOR SELECT USING (true);
-- CREATE POLICY "Allow read access" ON factory_config FOR SELECT USING (true);

-- Policy: Allow insert for scan_records (for check-in)
-- CREATE POLICY "Allow insert" ON scan_records FOR INSERT WITH CHECK (true);

-- ============================================
-- Sample Data (Optional - for testing)
-- ============================================
-- Uncomment and run separately if you want sample data

/*
-- Insert sample buses
INSERT INTO buses (bus_code, plate_no, is_active) VALUES
    ('BUS_01', 'WXY 01', TRUE),
    ('BUS_02', 'WXY 02', TRUE),
    ('BUS_03', 'WXY 03', TRUE),
    ('BUS_04', 'WXY 04', TRUE),
    ('BUS_05', 'WXY 05', TRUE)
ON CONFLICT (bus_code) DO NOTHING;

-- Insert sample trips for today
INSERT INTO bus_trips (bus_id, date, trip_name, arrival_start_time, arrival_end_time) 
SELECT 
    b.id,
    CURRENT_DATE,
    shift.name,
    shift.start_time::TIME,
    shift.end_time::TIME
FROM buses b
CROSS JOIN (
    VALUES 
        ('Morning Shift', '06:00', '09:00'),
        ('Night Shift', '18:00', '21:00')
) AS shift(name, start_time, end_time)
WHERE b.bus_code IN ('BUS_01', 'BUS_02', 'BUS_03')
ON CONFLICT (bus_id, date, trip_name) DO NOTHING;
*/

-- ============================================
-- Verification Queries
-- ============================================
-- Run these to verify the schema was created correctly

-- SELECT * FROM buses;
-- SELECT * FROM bus_trips;
-- SELECT * FROM factory_config;
-- SELECT * FROM v_trip_summary WHERE trip_date = CURRENT_DATE;

-- ============================================
-- Success Message
-- ============================================
DO $$
BEGIN
    RAISE NOTICE '✅ Database schema created successfully!';
    RAISE NOTICE '📋 Tables created: buses, bus_trips, scan_records, factory_config';
    RAISE NOTICE '👁️ Views created: v_trip_summary, v_scan_records_detail';
    RAISE NOTICE '🔧 Functions created: get_arrival_count, has_device_checked_in, haversine_distance';
END $$;
