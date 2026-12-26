"""Fetch regular-season Statcast pitch rows, one validated game date at a time.

python3 -B analytics/download.py                  # 2023, 2024 and 2025
python3 -B analytics/download.py --years 2024     # one season
python3 -B analytics/download.py --verify-only    # check cached data offline

Sources: https://baseballsavant.mlb.com/csv-docs and MLB's schedule API.
A manifest row is written only after the exact set of scheduled game IDs matches.
This checks game coverage and CSV integrity, not completeness of individual pitches.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import sys
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

RAW = Path(__file__).with_name("raw")
YEARS = (2023, 2024, 2025)
REQUIRED = set("""game_pk game_date home_team away_team game_type inning inning_topbot
outs_when_up on_1b on_2b on_3b home_score away_score at_bat_number pitch_number
post_home_score post_away_score""".split())
COLUMNS = ("date", "games", "rows", "sha256", "game_pks", "source")


def request(url):
    for attempt in range(4):
        try:
            with urlopen(url, timeout=120) as response:
                return response.read()
        except OSError as exc:
            if isinstance(exc, HTTPError) and exc.code < 500 and exc.code not in (408, 429):
                raise
            if attempt == 3 or 'nodename nor servname' in str(exc):
                raise
            delay = 2 ** (attempt + 1)
            if isinstance(exc, HTTPError) and exc.headers:
                retry = exc.headers.get("Retry-After")
                if retry:
                    if not retry.isdigit() or int(retry) > 120:
                        raise
                    delay = max(delay, int(retry))
            time.sleep(delay)


def schedule(folder, year, offline):
    path = folder / f"schedule-{year}.json"
    if not path.exists() and offline:
        raise ValueError(f"Missing {path}")
    url = f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&season={year}&gameType=R"
    raw = path.read_bytes() if path.exists() else request(url)
    by_day = defaultdict(set)
    for day in json.loads(raw)["dates"]:
        for game in day["games"]:
            if game["gameType"] != "R" or game["status"]["abstractGameState"] != "Final":
                continue
            if game["status"]["detailedState"] in ("Cancelled", "Postponed"):
                continue
            stamp = game["officialDate"]
            if date.fromisoformat(stamp).year != year:
                raise ValueError(f"Unexpected schedule date {stamp}")
            by_day[stamp].add(int(game["gamePk"]))
    if not by_day:
        raise ValueError(f"No completed games for {year}")
    if not path.exists():
        tmp = path.with_suffix(".part")
        tmp.write_bytes(raw)
        tmp.replace(path)
    return by_day


def savant_url(day):
    query = urlencode(dict(all="true", type="details", player_type="pitcher",
                           hfGT="R|", game_date_gt=day, game_date_lt=day,
                           min_pitches=0, min_results=0, min_abs=0))
    return "https://baseballsavant.mlb.com/statcast_search/csv?" + query


def check(raw, day, expected):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    fields = next(reader, [])
    missing = REQUIRED.difference(fields)
    if missing:
        raise ValueError(f"{day} missing CSV fields {sorted(missing)}")
    game, stamp, kind = [fields.index(k) for k in ("game_pk", "game_date", "game_type")]
    found = set()
    count = 0
    for row in reader:
        if not row:
            continue
        if len(row) != len(fields) or row[stamp] != day or row[kind] != "R":
            raise ValueError(f"{day} invalid row at line {reader.line_num}")
        found.add(int(row[game]))
        count += 1
    if found != expected:
        raise ValueError(f"{day} missing games {expected-found}, unexpected games {found-expected}")
    return dict(date=day, games=len(found), rows=count, sha256=hashlib.sha256(raw).hexdigest(),
                game_pks=" ".join(map(str, sorted(found))), source=savant_url(day))


def acquire(folder, day, expected, offline=False, digest=None):
    path = folder / f"{day}.csv.gz"
    if path.exists():
        record = check(gzip.decompress(path.read_bytes()), day, expected)
        if digest and record["sha256"] != digest:
            raise ValueError(f"{day} cached CSV differs from manifest. Check {path}")
        return record
    if offline:
        raise ValueError(f"Missing {path}")
    time.sleep(1)
    raw = request(savant_url(day))
    record = check(raw, day, expected)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(gzip.compress(raw, compresslevel=3, mtime=0))
    tmp.replace(path)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", nargs="+", type=int, choices=YEARS, default=YEARS)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--out", type=Path, default=RAW)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for year in sorted(set(args.years)):
        dates = schedule(args.out, year, args.verify_only)
        manifest = args.out / f"manifest-{year}.csv"
        digests = {}
        if manifest.exists():
            with manifest.open(newline="") as source:
                digests = {r["date"]: r["sha256"] for r in csv.DictReader(source)}
        partial = manifest.with_suffix(".part")
        year_failed = False
        with partial.open("w", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=COLUMNS)
            writer.writeheader()
            for day, games in sorted(dates.items()):
                try:
                    record = acquire(args.out, day, games, args.verify_only, digests.get(day))
                except (ValueError, csv.Error, gzip.BadGzipFile, EOFError) as exc:
                    print(exc, file=sys.stderr)
                    failed += 1
                    year_failed = True
                    continue
                writer.writerow(record)
                out.flush()
                print(day, record["games"], "games,", record["rows"], "rows", flush=True)
        if not year_failed:
            partial.replace(manifest)
    if failed:
        raise SystemExit(f"{failed} missing or invalid dates. Review errors before training.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Download interrupted. Validated files are reusable. {error}")
