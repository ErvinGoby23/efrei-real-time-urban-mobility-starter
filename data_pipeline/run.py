from __future__ import annotations

from datetime import datetime, timezone

from data_pipeline.transform import transform_vehicles
from starter.api.dott_api import GBFSError, get_vehicles


def main() -> int:
    try:
        raw = get_vehicles()
    except GBFSError as exc:
        print(f"[ERREUR DOTT] {exc}")
        return 1

    df = transform_vehicles(raw, datetime.now(timezone.utc))
    print(f"Reçus : {len(raw)} | conservés : {len(df)}")
    print(f"Disponibles : {int(df['is_available'].sum())}")
    print(f"Remontées anciennes : {int(df['is_stale'].sum())}")
    print(f"Batterie moyenne : {df['battery_percent'].mean():.1f} %")
    print(df["battery_level"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())