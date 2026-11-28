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
fetch_data.py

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
