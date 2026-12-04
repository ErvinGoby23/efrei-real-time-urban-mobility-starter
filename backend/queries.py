# Un filtre à NULL est ignoré : les requêtes restent fixes et paramétrées.
VEHICLES = """
SELECT * FROM vehicles_current
WHERE (%(battery_min)s::float8 IS NULL OR battery_percent >= %(battery_min)s::float8)
  AND (%(battery_below)s::float8 IS NULL OR battery_percent < %(battery_below)s::float8)
  AND (%(range_min)s::float8 IS NULL OR range_km >= %(range_min)s::float8)
  AND (%(range_max)s::float8 IS NULL OR range_km <= %(range_max)s::float8)
  AND (%(available)s::boolean IS NULL OR is_available = %(available)s::boolean)
  AND (%(vehicle_type)s::text IS NULL OR vehicle_type_id = %(vehicle_type)s::text)
ORDER BY bike_id
LIMIT %(limit)s OFFSET %(offset)s
"""

VEHICLE = "SELECT * FROM vehicles_current WHERE bike_id = %(bike_id)s"

VEHICLE_TYPES = """
SELECT DISTINCT vehicle_type_id FROM vehicles_current ORDER BY vehicle_type_id
"""

LATEST_KPIS = "SELECT * FROM kpi_history ORDER BY snapshot_at DESC LIMIT 1"

# Les points les plus récents de la période, remis dans l'ordre chronologique.
KPI_HISTORY = """
SELECT * FROM (
    SELECT * FROM kpi_history
    WHERE (%(start)s::timestamptz IS NULL OR snapshot_at >= %(start)s::timestamptz)
      AND (%(end)s::timestamptz IS NULL OR snapshot_at <= %(end)s::timestamptz)
    ORDER BY snapshot_at DESC
    LIMIT %(limit)s
) AS recent
ORDER BY snapshot_at
"""

BATTERY_LEVELS = """
SELECT battery_level AS label, count(*) AS count
FROM vehicles_current GROUP BY battery_level ORDER BY battery_level
"""

# Autonomie regroupée par tranches de 10 km.
RANGES = """
SELECT (floor(range_km / 10) * 10)::int AS from_km, count(*) AS count
FROM vehicles_current WHERE range_km IS NOT NULL
GROUP BY from_km ORDER BY from_km
"""

# Chaque véhicule n'a qu'un statut : désactivé passe avant réservé.
STATUSES = """
SELECT CASE
           WHEN is_disabled THEN 'disabled'
           WHEN is_reserved THEN 'reserved'
           WHEN is_available THEN 'available'
           ELSE 'unknown'
       END AS label,
       count(*) AS count
FROM vehicles_current GROUP BY label ORDER BY label
"""

WEATHER = "SELECT * FROM weather_current ORDER BY snapshot_at DESC LIMIT 1"