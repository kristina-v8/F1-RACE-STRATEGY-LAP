#!/usr/bin/env python3
"""Download race results, pit stops and lap times from the Jolpica-F1 API.

Usage:
    python3 scripts/fetch_data.py                 # 2025 and 2026
    python3 scripts/fetch_data.py --seasons 2024 2025

Writes data/races.json and data/races.js, which index.html loads.

Jolpica allows 4 requests per second and 500 requests per hour without a key,
and one race needs about 13 requests. A full two-season download takes roughly
an hour. Answers are cached in .cache/, so if the script stops you can run it
again and it continues where it left off.

Data source: Jolpica-F1 (https://github.com/jolpica/jolpica-f1), licensed
CC BY-NC-SA 4.0. Please read their terms of use before running this.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE_URL = "https://api.jolpi.ca/ergast/f1"
PAUSE = 0.35          # seconds between requests, keeps us under 4 per second
THROTTLE_WAIT = 70    # seconds to wait when the API says slow down
MAX_TRIES = 10
CACHE_DIR = ".cache"


def to_ms(text):
    """'1:36.094' or '23.386' -> milliseconds."""
    if text is None or text == "":
        return None
    parts = str(text).split(":")
    seconds = float(parts[0]) * 60 + float(parts[1]) if len(parts) == 2 else float(parts[0])
    return round(seconds * 1000)


class Client:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.requests = 0
        os.makedirs(CACHE_DIR, exist_ok=True)

    def get(self, path):
        url = self.base_url + path
        cache_file = os.path.join(CACHE_DIR, hashlib.sha1(url.encode()).hexdigest() + ".json")
        if os.path.exists(cache_file):
            with open(cache_file, encoding="utf-8") as f:
                return json.load(f)
        for attempt in range(MAX_TRIES):
            self.requests += 1
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "race-strategy-lab (student project)"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    body = resp.read().decode("utf-8")
                data = json.loads(body)["MRData"]
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                time.sleep(PAUSE)
                return data
            except (urllib.error.URLError, ValueError, KeyError) as exc:
                print(f"  waiting {THROTTLE_WAIT}s ({exc})", flush=True)
                time.sleep(THROTTLE_WAIT)
        raise RuntimeError("gave up on " + url)

    def get_all(self, path, pick):
        """Follow pagination (100 rows per page) and collect pick(MRData) from each page."""
        offset, total, out = 0, 1, []
        sep = "&" if "?" in path else "?"
        while offset < total:
            data = self.get(f"{path}{sep}limit=100&offset={offset}")
            total = int(data["total"])
            out.append(pick(data))
            offset += 100
        return out


def fetch_race(client, season, round_no, info):
    base = f"/{season}/{round_no}"
    race = client.get(base + "/results.json?limit=100")["RaceTable"]["Races"]
    if not race or not race[0].get("Results"):
        return None
    results = []
    for r in race[0]["Results"]:
        fastest = r.get("FastestLap")
        results.append([
            r["Driver"]["driverId"], r["Driver"].get("code", ""),
            r["Constructor"]["constructorId"], r["Constructor"]["name"],
            int(r["grid"]), int(r["position"]), r["positionText"], r["status"],
            int(r["laps"]), float(r["points"]),
            int(fastest["rank"]) if fastest else None,
        ])

    pits = []
    pages = client.get_all(base + "/pitstops.json",
                           lambda m: (m["RaceTable"]["Races"][0]["PitStops"] if m["RaceTable"]["Races"] else []))
    for page in pages:
        for p in page:
            pits.append([p["driverId"], int(p["lap"]), int(p["stop"]), to_ms(p.get("duration"))])

    lap_t, lap_p = {}, {}
    pages = client.get_all(base + "/laps.json",
                           lambda m: (m["RaceTable"]["Races"][0]["Laps"] if m["RaceTable"]["Races"] else []))
    for page in pages:
        for lap in page:
            n = int(lap["number"])
            for t in lap["Timings"]:
                for store, value in ((lap_t, to_ms(t.get("time"))), (lap_p, int(t["position"]))):
                    row = store.setdefault(t["driverId"], [])
                    while len(row) < n:
                        row.append(None)
                    row[n - 1] = value

    return {
        "season": season, "round": round_no, "name": info["raceName"], "date": info["date"],
        "circuit": info["Circuit"]["circuitName"],
        "locality": info["Circuit"]["Location"]["locality"],
        "country": info["Circuit"]["Location"]["country"],
        "results": results, "pits": pits, "lapT": lap_t, "lapP": lap_p,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seasons", nargs="+", type=int, default=[2025, 2026])
    ap.add_argument("--out", default="data", help="output folder (default: data)")
    ap.add_argument("--base-url", default=BASE_URL, help="API address, only changed for testing")
    args = ap.parse_args()

    client = Client(args.base_url)
    today = dt.date.today().isoformat()
    races = []
    for season in sorted(args.seasons):
        schedule = client.get(f"/{season}.json?limit=100")["RaceTable"]["Races"]
        for info in schedule:
            if info["date"] >= today:
                continue
            key = f"{season} round {info['round']} {info['raceName']}"
            print("Fetching", key, flush=True)
            rec = fetch_race(client, season, int(info["round"]), info)
            if rec is None:
                print("  no results yet, skipped")
                continue
            races.append(rec)

    out = {
        "fetched": dt.date.today().strftime("%d %B %Y").lstrip("0"),
        "source": "Jolpica-F1 API (https://api.jolpi.ca/ergast/f1/). Data licensed CC BY-NC-SA 4.0.",
        "seasons": sorted(args.seasons),
        "races": races,
    }
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "races.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    with open(os.path.join(args.out, "races.js"), "w", encoding="utf-8") as f:
        f.write("// Generated by scripts/fetch_data.py. Do not edit by hand.\n")
        f.write("// Source: Jolpica-F1 API, licensed CC BY-NC-SA 4.0.\n")
        f.write("window.F1_STRATEGY_DATA = " + json.dumps(out, separators=(",", ":")) + ";\n")
    print(f"Done: {len(races)} races, {client.requests} requests. Wrote {args.out}/races.json and races.js")


if __name__ == "__main__":
    sys.exit(main())
