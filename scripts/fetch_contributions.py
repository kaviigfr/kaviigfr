"""Fetch a GitHub contribution calendar and save normalized daily records."""

import argparse
from datetime import date, datetime, time, timedelta, timezone
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.request import Request, build_opener

DATA_PATH = Path(__file__).resolve().parents[1] / "assets" / "contributions.json"
API_URL = "https://api.github.com/graphql"
LEVELS = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}
QUERY = """
query DragonCalendar($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    login
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays { date contributionCount contributionLevel }
        }
      }
    }
  }
}
"""


class ContributionError(ValueError):
    """A calendar or request error safe to show in the CLI."""


def valid_username(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", value)


def iso_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ContributionError("Invalid contribution date. Expected YYYY-MM-DD.") from None
    if parsed.isoformat() != value:
        raise ContributionError("Invalid contribution date. Expected YYYY-MM-DD.")
    return parsed


def validate_calendar(data):
    if not isinstance(data, dict) or not valid_username(data.get("username")):
        raise ContributionError("Contribution data must include a valid GitHub username.")
    start = iso_date(data.get("start_date"))
    end = iso_date(data.get("end_date"))
    if not 0 <= (end - start).days <= 365:
        raise ContributionError("Contribution date range must span at most one year.")

    days = data.get("days")
    if not isinstance(days, list) or not days:
        raise ContributionError("Contribution data contains no calendar days.")
    levels = {}
    for day in days:
        if not isinstance(day, dict):
            raise ContributionError("Invalid contribution day.")
        day_date = iso_date(day.get("date"))
        if not start <= day_date <= end or day_date in levels:
            raise ContributionError("Contribution date is duplicated or outside the requested range.")
        count, level = day.get("count"), day.get("level")
        if type(count) is not int or count < 0 or type(level) is not int or not 0 <= level <= 4:
            raise ContributionError("Invalid contribution count or intensity level.")
        if (count == 0) != (level == 0):
            raise ContributionError("Contribution count and intensity level disagree.")
        levels[day_date] = level
    return end, levels


def normalize_response(payload, username, start, end):
    if not isinstance(payload, dict):
        raise ContributionError("Invalid GitHub GraphQL response.")
    if payload.get("errors"):
        raise ContributionError("GitHub GraphQL rejected the query. Check the account, token access, or API rate limit.")
    try:
        user = payload["data"]["user"]
        if user is None:
            raise ContributionError("GitHub did not return the requested user.")
        login = user["login"]
        weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    except (KeyError, TypeError):
        raise ContributionError("GitHub response is missing the contribution calendar.") from None
    if not valid_username(login) or login.lower() != username.lower() or not isinstance(weeks, list):
        raise ContributionError("Invalid GitHub calendar or unexpected account.")

    days = []
    for week in weeks:
        if not isinstance(week, dict) or not isinstance(week.get("contributionDays"), list):
            raise ContributionError("Invalid week in GitHub contribution calendar.")
        for day in week["contributionDays"]:
            if not isinstance(day, dict):
                raise ContributionError("Invalid day in GitHub contribution calendar.")
            day_date = iso_date(day.get("date"))
            if start <= day_date <= end:
                level = day.get("contributionLevel")
                if not isinstance(level, str) or level not in LEVELS:
                    raise ContributionError("Unknown GitHub contribution level.")
                days.append({"date": day_date.isoformat(), "count": day.get("contributionCount"),
                             "level": LEVELS[level]})

    data = {"username": login, "start_date": start.isoformat(), "end_date": end.isoformat(),
            "days": sorted(days, key=lambda day: day["date"])}
    validate_calendar(data)
    return data


def grid_levels(data, columns):
    """Return column-major Sunday-first levels, with None for undated slots."""
    end, days = validate_calendar(data)
    sunday = end - timedelta(days=(end.weekday() + 1) % 7)
    first = sunday - timedelta(weeks=columns - 1)
    return [days.get(first + timedelta(days=offset)) for offset in range(columns * 7)]


def load_calendar(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        raise ContributionError(f"Cannot read {path}. Run scripts/fetch_contributions.py first.") from None
    except ValueError:
        raise ContributionError(f"Invalid contribution JSON in {path}.") from None


def fetch_calendar(username, token, now):
    if not valid_username(username):
        raise ContributionError("Set GITHUB_USERNAME to a valid GitHub login.")
    if not token or not token.isascii() or any(not 33 <= ord(char) <= 126 for char in token):
        raise ContributionError("Set GITHUB_TOKEN to a GitHub API token.")
    now = now.astimezone(timezone.utc)
    end = now.date()
    # For Feb 29, use Feb 28 as the anniversary in the preceding year.
    anniversary = end.replace(year=end.year - 1, day=28 if (end.month, end.day) == (2, 29) else end.day)
    start = anniversary + timedelta(days=1)
    variables = {"login": username, "from": datetime.combine(start, time.min, timezone.utc).isoformat(),
                 "to": now.isoformat(timespec="seconds")}
    request = Request(API_URL, data=json.dumps({"query": QUERY, "variables": variables}).encode("utf-8"),
                      headers={"Accept": "application/json", "Content-Type": "application/json",
                               "User-Agent": "golden-dragon-visualizer"}, method="POST")
    # Keep the credential on the original request if the server redirects.
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    try:
        with build_opener().open(request, timeout=20) as response:
            payload = json.load(response)
    except HTTPError as error:
        status = error.code
        error.close()
        if status == 401:
            message = "GitHub authentication failed. Check GITHUB_TOKEN."
        elif status in (403, 429):
            message = f"GitHub returned HTTP {status}. Check token access and API rate limits."
        else:
            message = f"GitHub GraphQL returned HTTP {status}."
        raise ContributionError(message) from None
    except (OSError, HTTPException):
        raise ContributionError("Could not reach GitHub GraphQL or the request timed out.") from None
    except ValueError:
        raise ContributionError("GitHub GraphQL returned invalid JSON.") from None
    return normalize_response(payload, username, start, end)


def save_calendar(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            with output:
                json.dump(data, output, indent=2)
                output.write("\n")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATA_PATH, help="Destination JSON file.")
    args = parser.parse_args()
    try:
        data = fetch_calendar(os.environ.get("GITHUB_USERNAME"), os.environ.get("GITHUB_TOKEN"),
                              datetime.now(timezone.utc))
        save_calendar(args.output, data)
    except ContributionError as error:
        parser.exit(1, f"{error}\n")
    except OSError:
        parser.exit(1, f"Cannot save contribution data to {args.output}.\n")
    print(f"Saved {len(data['days'])} contribution days for {data['username']} to {args.output}")


if __name__ == "__main__":
    main()
