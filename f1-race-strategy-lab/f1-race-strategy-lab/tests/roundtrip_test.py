#!/usr/bin/env python3
"""Check that scripts/fetch_data.py turns Ergast-style answers into the stored data format.

It starts a small local server that answers like the Jolpica API for two races taken
from data/races.json, runs the fetch script against it, and compares the output with
the stored races. No internet connection is needed.

Run from the project folder:  python3 tests/roundtrip_test.py
"""

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORED = json.load(open(os.path.join(ROOT, "data", "races.json"), encoding="utf-8"))["races"]
PICK = [r for r in STORED if (r["season"], r["round"]) in {(2026, 4), (2025, 1)}]


def fmt(ms):
    if ms is None:
        return None
    s = ms / 1000
    return f"{int(s // 60)}:{s % 60:06.3f}" if s >= 60 else f"{s:.3f}"


def mrdata(total, limit, offset, table):
    return {"MRData": {"total": str(total), "limit": str(limit), "offset": str(offset), "RaceTable": table}}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        limit, offset = int(q.get("limit", ["30"])[0]), int(q.get("offset", ["0"])[0])
        parts = u.path.replace("/ergast/f1/", "").replace(".json", "").split("/")
        season = int(parts[0])
        if len(parts) == 1:
            races = [{"round": str(r["round"]), "raceName": r["name"], "date": r["date"],
                      "Circuit": {"circuitName": r["circuit"],
                                  "Location": {"locality": r["locality"], "country": r["country"]}}}
                     for r in PICK if r["season"] == season]
            return self.reply(mrdata(len(races), limit, offset, {"Races": races}))
        rec = next(r for r in PICK if r["season"] == season and r["round"] == int(parts[1]))
        kind = parts[2]
        if kind == "results":
            rows = [{"Driver": {"driverId": x[0], "code": x[1]}, "Constructor": {"constructorId": x[2], "name": x[3]},
                     "grid": str(x[4]), "position": str(x[5]), "positionText": x[6], "status": x[7],
                     "laps": str(x[8]), "points": str(x[9]),
                     **({"FastestLap": {"rank": str(x[10])}} if x[10] is not None else {})} for x in rec["results"]]
            return self.reply(mrdata(len(rows), limit, offset, {"Races": [{"Results": rows}]}))
        if kind == "pitstops":
            rows = [{"driverId": p[0], "lap": str(p[1]), "stop": str(p[2]), "duration": fmt(p[3])} for p in rec["pits"]]
            page = rows[offset:offset + limit]
            return self.reply(mrdata(len(rows), limit, offset, {"Races": [{"PitStops": page}]}))
        if kind == "laps":
            flat = []
            for lap in range(1, max(len(v) for v in rec["lapT"].values()) + 1):
                for d, times in rec["lapT"].items():
                    if lap <= len(times) and times[lap - 1] is not None:
                        flat.append((lap, d, times[lap - 1], rec["lapP"][d][lap - 1]))
            page, laps = flat[offset:offset + limit], {}
            for lap, d, t, p in page:
                laps.setdefault(lap, []).append({"driverId": d, "time": fmt(t), "position": str(p)})
            rows = [{"number": str(n), "Timings": t} for n, t in laps.items()]
            return self.reply(mrdata(len(flat), limit, offset, {"Races": [{"Laps": rows}]}))
        self.send_response(404)
        self.end_headers()


def main():
    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/ergast/f1"
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "out")
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "fetch_data.py"), "--seasons", "2025", "2026",
                        "--out", out, "--base-url", base], cwd=tmp, check=True, capture_output=True)
        got = json.load(open(os.path.join(out, "races.json"), encoding="utf-8"))["races"]
    server.shutdown()
    assert len(got) == len(PICK), (len(got), len(PICK))
    for g, want in zip(got, PICK):
        for key in ("season", "round", "name", "date", "circuit", "results", "pits", "lapT", "lapP"):
            assert g[key] == want[key], f"{want['season']} round {want['round']}: {key} differs"
    print("OK:", len(got), "races round-trip exactly")


if __name__ == "__main__":
    main()
