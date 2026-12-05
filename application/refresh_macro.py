import argparse
import csv
import json
import os
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from macro_model import SERIES, SNAPSHOT, validated_history, offset_month


LSE_ROOT = "https://download.londonstrategicedge.com/v3/"
CPI_TRENDS = "https://indiainflation.com/api/trends?limit=200"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
START = "2016-01-01"


def read_url(url):
    request = Request(url, headers={"User-Agent": "StartupStressTest/1.0"})
    with urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8-sig")


def get_lse(endpoint, api_key, **params):
    if not api_key:
        raise ValueError("Set LSE_KEY in your local shell to use London Strategic Edge.")
    url = LSE_ROOT + endpoint + "?" + urlencode(params)
    # Redirects may target a different host. Keep the key on the documented API host.
    class NoRedirectHandler(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    request = Request(url, headers={"X-API-Key": api_key})
    with build_opener(NoRedirectHandler()).open(request, timeout=20) as response:
        return json.load(response)


def update_observations(rows, date_key, value_key):
    this_month = date.today().isoformat()[:7]
    return sorted([
        [offset_month(row[date_key][:7], 0), float(row[value_key])]
        for row in rows
        if row[value_key] not in (None, "", ".") and START[:7] <= row[date_key][:7] < this_month
    ])


def public_series(key):
    if key == "cpi":
        rows = json.loads(read_url(CPI_TRENDS))["data"]
        if not all(row.get("dataset") == "CPI" and row.get("sector") == "Combined"
                   and row.get("label") == "All Items" for row in rows):
            raise ValueError("Expected the combined all-India headline CPI series.")
        return {
            "source": "IndiaInflation.com, from MoSPI data (linked CPI, 2024=100)",
            "url": "https://indiainflation.com/data",
            "observations": update_observations(rows, "observation_month", "index_value"),
        }

    series_id, source = {
        "usd_inr": ("EXINUS", "Federal Reserve Board (G.5), via FRED"),
        "brent": ("MCOILBRENTEU", "U.S. Energy Information Administration, via FRED"),
    }[key]
    rows = csv.DictReader(read_url(FRED_CSV + "?" + urlencode({"id": series_id, "cosd": START})).splitlines())
    return {
        "source": source,
        "url": "https://fred.stlouisfed.org/series/" + series_id,
        "observations": update_observations(rows, "observation_date", series_id),
    }


def lse_series(code, api_key):
    data = get_lse("macro/series", api_key, kind="observation", code=code, **{"from": START})
    return {
        "source": f"London Strategic Edge · {code}",
        "url": "https://www.londonstrategicedge.com/docs/",
        "observations": update_observations(data["rows"], "day", "value"),
    }


def write_snapshot(snapshot):
    histories = validated_history(snapshot)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=SNAPSHOT.parent, delete=False) as stream:
        staged = Path(stream.name)
        try:
            json.dump(snapshot, stream, separators=(",", ":"), allow_nan=False)
        except Exception:
            stream.close()
            staged.unlink(missing_ok=True)
            raise
    try:
        staged.replace(SNAPSHOT)
    finally:
        staged.unlink(missing_ok=True)
    latest = {key: months[-1] for key, (months, _) in histories.items()}
    print(f"Snapshot updated. Latest saved months: {latest}")


def refresh_public_snapshot():
    write_snapshot({indicator: public_series(indicator) for indicator in SERIES})


def main():
    parser = argparse.ArgumentParser(description="Refresh the simulator's monthly macro data on demand.")
    commands = parser.add_subparsers(dest="command", required=True)
    refresh = commands.add_parser("refresh", help="Download and validate all three indicator series.")
    refresh.add_argument("--lse-cpi-code", help="Monthly India CPI index, not an inflation rate.")
    refresh.add_argument("--lse-usd-inr-code", help="Monthly average in INR per USD.")
    refresh.add_argument("--lse-brent-code", help="Monthly average Brent crude in USD per barrel.")
    catalogue = commands.add_parser("catalogue", help="Search London Strategic Edge observation series.")
    catalogue.add_argument("query")
    catalogue.add_argument("--country", help="Optional two-letter country code, such as IN.")
    options = parser.parse_args()
    api_key = os.getenv("LSE_KEY")
    try:
        if options.command == "catalogue":
            params = {"kind": "observation", "q": options.query, "limit": 25}
            if options.country:
                params["country"] = options.country.upper()
            data = get_lse("macro", api_key, **params)
            for item in data["series"]:
                print(f"{item['code']} | {item['name']} | {item.get('unit')} | {item.get('frequency')}")
            return

        snapshot = {}
        for key in SERIES:
            code = getattr(options, f"lse_{key}_code")
            snapshot[key] = lse_series(code, api_key) if code else public_series(key)
        write_snapshot(snapshot)
    except HTTPError as exc:
        parser.exit(1, f"Data provider returned HTTP {exc.code}. Existing snapshot was kept.\n")
    except (KeyError, TypeError, ValueError, URLError, OSError) as exc:
        parser.exit(1, f"Could not complete the request. Existing snapshot was kept. {exc}\n")


if __name__ == "__main__":
    main()
