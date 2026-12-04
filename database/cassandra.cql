-- Un seul nœud en local : RF=1 (RF=3 sur Kubernetes).
CREATE KEYSPACE IF NOT EXISTS mobility
WITH replication = {'class': 'NetworkTopologyStrategy', 'datacenter1': 1};

-- Historique : une partition par snapshot, une ligne par véhicule.
CREATE TABLE IF NOT EXISTS mobility.vehicle_history (
    snapshot_at     timestamp,
    bike_id         text,
    vehicle_type_id text,
    lat             double,
    lon             double,
    battery_percent double,
    range_km        double,
    is_disabled     boolean,
    is_reserved     boolean,
    is_available    boolean,
    battery_level   text,
    last_reported   timestamp,
    is_stale        boolean,
    PRIMARY KEY ((snapshot_at), bike_id)
);

-- Historique météo : une partition par jour, du plus récent au plus ancien.
CREATE TABLE IF NOT EXISTS mobility.weather_history (
    day              date,
    snapshot_at      timestamp,
    temperature_c    double,
    humidity_percent double,
    precipitation_mm double,
    wind_speed_kmh   double,
    observed_at      timestamp,
    PRIMARY KEY ((day), snapshot_at)
) WITH CLUSTERING ORDER BY (snapshot_at DESC);
