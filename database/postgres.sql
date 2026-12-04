-- État actuel de la flotte : remplacé à chaque chargement.
CREATE TABLE IF NOT EXISTS vehicles_current (
    bike_id         text PRIMARY KEY,
    vehicle_type_id text NOT NULL,
    lat             double precision NOT NULL,
    lon             double precision NOT NULL,
    battery_percent double precision,
    range_km        double precision,
    is_disabled     boolean,
    is_reserved     boolean,
    is_available    boolean NOT NULL,
    battery_level   text NOT NULL,
    last_reported   timestamptz,
    is_stale        boolean NOT NULL,
    snapshot_at     timestamptz NOT NULL
);

-- Dernière météo connue : une seule ligne.
CREATE TABLE IF NOT EXISTS weather_current (
    temperature_c    double precision,
    humidity_percent double precision,
    precipitation_mm double precision,
    wind_speed_kmh   double precision,
    observed_at      timestamptz,
    snapshot_at      timestamptz PRIMARY KEY
);

-- Indicateurs de chaque collecte, pour les courbes d'évolution.
CREATE TABLE IF NOT EXISTS kpi_history (
    snapshot_at         timestamptz PRIMARY KEY,
    total_vehicles      integer NOT NULL,
    available_vehicles  integer NOT NULL,
    disabled_vehicles   integer NOT NULL,
    reserved_vehicles   integer NOT NULL,
    critical_vehicles   integer NOT NULL,
    stale_vehicles      integer NOT NULL,
    avg_battery_percent double precision,
    avg_range_km        double precision
);
