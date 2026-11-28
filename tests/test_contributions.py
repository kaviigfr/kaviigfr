from datetime import date, datetime, timedelta, timezone
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts.fetch_contributions import (
    API_URL, ContributionError, fetch_calendar, grid_levels, load_calendar,
    normalize_response, save_calendar,
)


def github_day(day, level="NONE", count=0):
    return {"date": day, "contributionLevel": level, "contributionCount": count}


def response(*weeks):
    calendar = {"weeks": [{"contributionDays": week} for week in weeks]}
    return {"data": {"user": {"login": "kaviigfr", "contributionsCollection": {
        "contributionCalendar": calendar,
    }}}}


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.start = date(2025, 4, 2)
        self.end = date(2025, 4, 7)

    def normalize(self, payload):
        return normalize_response(payload, "KAVIIGFR", self.start, self.end)

    def test_normalizes_github_levels_and_filters_calendar_padding(self):
        data = self.normalize(response(
            [github_day("2025-04-06", "FOURTH_QUARTILE", 19),
             github_day("2025-04-07"), github_day("2025-04-08")],
            [github_day("2025-04-01"), github_day("2025-04-02", "FIRST_QUARTILE", 1),
             github_day("2025-04-03", "SECOND_QUARTILE", 4),
             github_day("2025-04-04", "THIRD_QUARTILE", 7)],
        ))
        self.assertEqual(data["username"], "kaviigfr")
        self.assertEqual([day["level"] for day in data["days"]], [1, 2, 3, 4, 0])
        self.assertEqual([day["count"] for day in data["days"]], [1, 4, 7, 19, 0])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "calendar.json"
            save_calendar(path, data)
            self.assertEqual(load_calendar(path), data)

    def test_aligns_partial_weeks_without_shifting_missing_days(self):
        data = self.normalize(response(
            [github_day("2025-04-02", "FIRST_QUARTILE", 1), github_day("2025-04-04")],
            [github_day("2025-04-06", "THIRD_QUARTILE", 12), github_day("2025-04-07")],
        ))
        levels = grid_levels(data, 53)
        self.assertEqual(len(levels), 371)
        self.assertEqual(levels[:-14], [None] * 357)
        self.assertEqual(levels[-14:], [
            None, None, None, 1, None, 0, None,
            3, 0, None, None, None, None, None,
        ])

    def test_keeps_most_recent_weeks_when_year_spans_54_columns(self):
        start, end = date(2023, 9, 2), date(2024, 9, 1)
        days = [github_day((start + timedelta(days=i)).isoformat(), "FIRST_QUARTILE", 1)
                for i in range(366)]
        days[0] = github_day(start.isoformat(), "FOURTH_QUARTILE", 20)
        data = normalize_response(response(*(days[i:i+7] for i in range(0, len(days), 7))),
                                  "kaviigfr", start, end)
        self.assertEqual(len(data["days"]), 366)
        self.assertEqual(grid_levels(data, 53), [1] * 365 + [None] * 6)

    def test_rejects_invalid_or_duplicate_records(self):
        for records in (
            [github_day("2025-04-02", "UNRECOGNIZED", 3)],
            [github_day("2025-04-02", "FIRST_QUARTILE", True)],
            [github_day("2025-04-02", "NONE", 3)],
            [github_day("2025-02-30")],
            [github_day("2025-04-02"), github_day("2025-04-02")],
        ):
            with self.subTest(records=records), self.assertRaises(ContributionError):
                self.normalize(response(records))

    def test_rejects_graphql_errors_even_with_data(self):
        payload = response([github_day("2025-04-02")])
        payload["errors"] = [{"message": "server diagnostic"}]
        with self.assertRaisesRegex(ContributionError, "rejected the query") as result:
            self.normalize(payload)
        self.assertNotIn("server diagnostic", str(result.exception))

    @patch("scripts.fetch_contributions.build_opener")
    def test_authenticated_request_uses_utc_year_range_and_timeout(self, build_opener):
        opener = build_opener.return_value
        opener.open.return_value = BytesIO(json.dumps(
            response([github_day("2024-02-29")])
        ).encode())
        now = datetime(2024, 2, 29, 6, 10, tzinfo=timezone.utc)
        data = fetch_calendar("kaviigfr", "test-token", now)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, API_URL)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.unredirected_hdrs["Authorization"], "Bearer test-token")
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 20)
        self.assertEqual(json.loads(request.data)["variables"], {
            "login": "kaviigfr", "from": "2023-03-01T00:00:00+00:00",
            "to": "2024-02-29T06:10:00+00:00",
        })
        self.assertEqual(data["end_date"], "2024-02-29")

    @patch("scripts.fetch_contributions.build_opener")
    def test_auth_errors_and_timeouts_fail_without_exposing_details(self, build_opener):
        opener = build_opener.return_value
        for error, message in (
            (HTTPError(API_URL, 401, "test-token", {}, BytesIO(b"test-token")), "authentication failed"),
            (TimeoutError("test-token"), "timed out"),
        ):
            opener.open.side_effect = error
            with self.subTest(message=message), self.assertRaisesRegex(ContributionError, message) as result:
                fetch_calendar("kaviigfr", "test-token", datetime.now(timezone.utc))
            self.assertNotIn("test-token", str(result.exception))


if __name__ == "__main__":
    unittest.main()
