import csv
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse

import download


DAY = "2024-04-01"


def pitches(*games, day=DAY, kind="R"):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=sorted(download.REQUIRED))
    writer.writeheader()
    for game in games:
        writer.writerow(dict(game_date=day, game_pk=game, game_type=kind))
    return buffer.getvalue().encode("utf-8-sig")


class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_schedule_excludes_non_games_and_keeps_doubleheader(self):
        games = [
            dict(gameType=kind, gamePk=i, officialDate=DAY,
                 status=dict(abstractGameState="Final", detailedState=status))
            for i, (kind, status) in enumerate([
                ("R", "Final"), ("R", "Completed Early"), ("R", "Postponed"),
                ("R", "Cancelled"), ("S", "Final")])
        ]
        raw = json.dumps({"dates": [{"games": games}]}).encode()
        with patch.object(download, "request", return_value=raw) as request:
            self.assertEqual(download.schedule(self.folder, 2024, False), {DAY: {0, 1}})
            self.assertEqual(download.schedule(self.folder, 2024, True), {DAY: {0, 1}})
            request.assert_called_once()

    def test_bad_response_never_becomes_a_cache_entry(self):
        for raw in [b"<html>limit</html>", pitches(1), pitches(1, 2, 3),
                    pitches(1, 2, day="2024-04-02"), pitches(1, 2, kind="S")]:
            with patch.object(download, "request", return_value=raw), patch("time.sleep"):
                with self.assertRaises(ValueError):
                    download.acquire(self.folder, DAY, {1, 2})
                self.assertFalse(list(self.folder.iterdir()))

    def test_offline_resume_and_modified_cache(self):
        raw = pitches(5, 2, 5)
        with patch.object(download, "request", return_value=raw) as request, patch("time.sleep"):
            row = download.acquire(self.folder, DAY, {2, 5})
            self.assertEqual(row["rows"], 3)
            self.assertEqual(row["game_pks"], "2 5")
            query = parse_qs(urlparse(row["source"]).query)
            self.assertEqual(query["hfGT"], ["R|"])
            self.assertEqual(query["game_date_gt"], [DAY])
            self.assertEqual(query["game_date_lt"], [DAY])
            self.assertEqual(download.acquire(self.folder, DAY, {2, 5}, True), row)
            (self.folder / f"{DAY}.csv.gz").write_bytes(gzip.compress(pitches(5, 2)))
            with self.assertRaisesRegex(ValueError, "differs from manifest"):
                download.acquire(self.folder, DAY, {2, 5}, True, row["sha256"])
            request.assert_called_once()

    def test_rate_limit_waits_before_retry(self):
        limit = HTTPError("https://example.org", 429, "Wait", {"Retry-After": "16"}, None)
        self.addCleanup(limit.close)
        with patch.object(download, "urlopen", side_effect=[limit, io.BytesIO(b"ok")]), \
                patch("time.sleep") as sleep:
            self.assertEqual(download.request("https://example.org"), b"ok")
            sleep.assert_called_once_with(16)

    def test_offline_does_not_request_missing_files(self):
        with patch.object(download, "request") as request:
            with self.assertRaisesRegex(ValueError, "Missing"):
                download.schedule(self.folder, 2024, True)
            with self.assertRaisesRegex(ValueError, "Missing"):
                download.acquire(self.folder, DAY, {1}, True)
            request.assert_not_called()
