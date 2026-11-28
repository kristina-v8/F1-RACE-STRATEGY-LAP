[fetch_data.py](https://github.com/user-attachments/files/35547487/fetch_data.py)[README.md](https://github.com/user-attachments/files/35547419/README.md)
# Race Strategy Lab

A small web app that shows how pit stop timing changed the result of each Formula 1 race in 2025 and 2026. Created by kristina-v8.

<img width="926" height="874" alt="Screenshot 2026-11-28 141432" src="https://github.com/user-attachments/assets/0647a7a9-8cdb-44fc-b58e-0d74a7c5f56e" />
<img width="910" height="412" alt="Screenshot 2026-11-28 141636" src="https://github.com/user-attachments/assets/b59ef3b5-3e96-4c45-9dbf-9004f92db9ef" />
<img width="925" height="692" alt="Screenshot 2026-11-28 141650" src="https://github.com/user-attachments/assets/b8c037cb-a3ca-44b2-954e-84cc9c5ce01c" />



## What it shows

- **Race trace.** Every driver's position on every lap, with a dot for each pit stop.
- **Undercut and overcut battles.** An undercut is stopping before the car ahead and coming out in front. An overcut is staying out longer and coming out in front. The app finds pairs of cars running next to each other, looks at who stopped first, and checks who was ahead two laps after both had stopped.
- **Stint pace.** Lap times between pit stops with a trend line, for one driver or two side by side.
- **Season tab.** Per team: stops per car, median first stop, pit lane time, undercuts and overcuts won, and how lap times changed within stints in each race.

## How to run it

Open `index.html` in a browser. There is nothing to install and no server is needed. To put it online, GitHub Pages works: Settings, Pages, deploy from the main branch.

## Where the data comes from

Results, pit stops and lap times come from the [Jolpica-F1 API](https://github.com/jolpica/jolpica-f1), an open Formula 1 database. The data was fetched on 25 November 2026 and covers 21 races from 2026 and 24 from 2025. The project was inspired by [FastF1](https://docs.fastf1.dev), the Python package for Formula 1 data. FastF1 gets its results and schedules from Jolpica too, but this app does not use FastF1's own timing feed, so it has no tyre compounds and no telemetry.

To download the data again:

```
[Uploa#!/usr/bin/env python3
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
ding fetch_data.py…]()


```

The script uses only the Python standard library. Jolpica allows 500 requests per hour without a key and this download needs about 600, so it takes around an hour and can be stopped and restarted. Please read Jolpica's terms of use before running it.

To check that the script still turns API answers into the stored format, run `python3 tests/roundtrip_test.py`. It uses a local test server and needs no internet.

## What the numbers can and cannot tell you

- Battle results are rough. Safety cars, slow stops and traffic can create or hide an undercut. Each battle has a confidence label and a checkbox hides the ones affected by a likely safety car.
- Safety car laps are guessed from jumps in the field's lap times. Races with red flags or heavy rain can give odd results.
- The stint trend line mixes tyre wear with the car getting lighter as fuel burns. The adjusted column adds back an assumed 0.03 seconds per lap. That number is an assumption, not a measurement. Many races show laps getting faster during a stint because of the fuel effect.
- Pit stop time is the whole time in the pit lane, not the time the car stood still.
- The data has no tyre compounds, so stints are numbered, not named.
- Team numbers are small, often 8 to 14 battles in a season, so they move a lot from one battle to the next.

## Licences

- The code (`index.html`, `scripts/`, `tests/`) is under the MIT licence, see `LICENSE`.
- The data in `data/` comes from Jolpica-F1 and is licensed CC BY-NC-SA 4.0: credit the source, no commercial use, share changes under the same licence. See `DATA_LICENSE.md`.

## Disclaimer

Unofficial project. It is not associated in any way with the Formula 1 companies. F1, FORMULA ONE, FORMULA 1, GRAND PRIX and related marks are trade marks of Formula One Licensing B.V.
