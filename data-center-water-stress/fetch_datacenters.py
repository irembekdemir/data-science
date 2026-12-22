"""Download US data center locations from OpenStreetMap (Overpass API) and tag each with its state.

Writes data/raw/osm/osm_datacenters.csv with columns: id, lat, lon, name, operator, type, state, state_abb.

Usage:
    python fetch_datacenters.py
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

QUERY = """[out:json][timeout:300];
area["ISO3166-1"="US"][admin_level=2]->.us;
( nwr["telecom"="data_center"](area.us);
  nwr["building"="data_center"](area.us); );
out center tags;"""

SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
# Overpass rejects requests without an identifying User-Agent (HTTP 406).
HEADERS = {"User-Agent": "data-center-water-stress/1.0 (student research project)"}
STATES_URL = "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_state_500k.zip"


def fetch_overpass(rounds: int = 3, wait_s: int = 30) -> dict:
    for _ in range(rounds):
        for url in SERVERS:
            try:
                r = requests.post(url, data={"data": QUERY}, headers=HEADERS, timeout=360)
                if r.status_code == 200 and r.text.lstrip().startswith("{"):
                    print(f"OSM data received from {url}")
                    return r.json()
                print(f"{url} -> HTTP {r.status_code}")
            except requests.RequestException as err:
                print(f"{url} -> {err}")
        print(f"All servers busy, retrying in {wait_s}s ...")
        time.sleep(wait_s)
    raise RuntimeError("Overpass servers unavailable; try again in a few minutes.")


def elements_to_frame(elements: list[dict]) -> pd.DataFrame:
    rows = []
    for e in elements:
        center = e.get("center", {})
        lat, lon = e.get("lat", center.get("lat")), e.get("lon", center.get("lon"))
        if lat is None or lon is None:
            continue
        tags = e.get("tags", {})
        rows.append({"id": f'{e["type"]}/{e["id"]}', "lat": lat, "lon": lon,
                     "name": tags.get("name"), "operator": tags.get("operator"), "type": e["type"]})
    return pd.DataFrame(rows).drop_duplicates("id")


def add_states(df: pd.DataFrame, states_src: str = STATES_URL) -> pd.DataFrame:
    states = gpd.read_file(states_src)[["NAME", "STUSPS", "geometry"]].to_crs("EPSG:4326")
    pts = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs="EPSG:4326")
    pts = gpd.sjoin(pts, states, how="inner", predicate="within")
    return (pts.rename(columns={"NAME": "state", "STUSPS": "state_abb"})
               .drop(columns=["geometry", "index_right"]))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default="data/raw/osm/osm_datacenters.csv")
    args = p.parse_args()

    df = add_states(elements_to_frame(fetch_overpass()["elements"]))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"{len(df):,} data centers in {df['state'].nunique()} states -> {out}")


if __name__ == "__main__":
    main()
