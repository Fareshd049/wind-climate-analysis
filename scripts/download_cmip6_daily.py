"""Download daily CMIP6 sfcWind at the model cell nearest to Dogger Bank (ESGF OPeNDAP).

Why not Pangeo here: its daily chunks hold the whole globe, so reading one point
would transfer about 10 GB. OPeNDAP lets the server extract the cell for us.
Dataset versions are the same as for the monthly data.

Usage (from the project root):
    python scripts/download_cmip6_daily.py            # skip existing files
    python scripts/download_cmip6_daily.py --force
"""

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import config  # noqa: E402

ESGF_SEARCH = "https://esgf-node.ornl.gov/esgf-1-5-bridge"
OPENDAP_HOST = "esgf-node.ornl.gov"


def find_opendap_urls(model: str, experiment: str) -> list:
    """OPeNDAP URLs of the pinned dataset version covering the analysis period."""
    query = urllib.parse.urlencode({
        "project": "CMIP6", "type": "File", "source_id": model, "experiment_id": experiment,
        "member_id": config.MEMBER, "table_id": "day", "variable_id": config.VARIABLE,
        "format": "application/solr+json", "limit": 1000})
    with urllib.request.urlopen(f"{ESGF_SEARCH}?{query}", timeout=90) as response:
        docs = json.load(response)["response"]["docs"]

    version_path = config.daily_instance_id(model, experiment).replace(".", "/")
    start, end = config.EXPERIMENTS[experiment]
    urls = set()
    for entry in (u for doc in docs for u in doc.get("url", [])):
        url = entry.split("|")[0]
        years = re.search(r"_(\d{4})\d{4}-(\d{4})\d{4}\.nc", url)
        if ("/dodsC/" in url and OPENDAP_HOST in url and version_path in url and years
                and int(years[1]) <= end and int(years[2]) >= start):
            urls.add(url.removesuffix(".html").replace("http://", "https://"))
    if not urls:
        raise RuntimeError(f"no OPeNDAP file found on {OPENDAP_HOST}")
    return sorted(urls)


def read_point(url: str, years: tuple, attempts: int = 4) -> xr.DataArray:
    """Daily series at the nearest cell; retries because ESGF nodes can be unstable."""
    for attempt in range(1, attempts + 1):
        try:
            with xr.open_dataset(url) as ds:
                series = ds[config.VARIABLE].sel(time=slice(str(years[0]), str(years[1])))
                return series.sel(config.DOGGER_BANK, method="nearest").load()
        except (OSError, RuntimeError) as err:
            if attempt == attempts:
                raise
            print(f"  retry {attempt}: {str(err)[:80]}")
            time.sleep(5 * attempt)


def download_one(model: str, experiment: str, force: bool) -> None:
    out_path = config.cmip6_daily_path(model, experiment)
    if out_path.exists() and not force:
        print(f"[skip] {out_path.name} already exists")
        return
    urls = find_opendap_urls(model, experiment)
    years = config.EXPERIMENTS[experiment]
    print(f"[open] {model} {experiment}: {len(urls)} file(s)", flush=True)
    series = xr.concat([read_point(url, years) for url in urls], dim="time").sortby("time")

    expected = xr.date_range(f"{years[0]}-01-01", f"{years[1]}-12-31", freq="D")
    if series.sizes["time"] != len(expected) or not series.indexes["time"].is_unique:
        raise ValueError(f"{series.sizes['time']} days, expected {len(expected)}")
    if series.attrs.get("units") != "m s-1" or bool(series.isnull().any()):
        raise ValueError("unexpected units or missing values")

    ds = series.to_dataset(name=config.VARIABLE)
    ds.attrs = {"esgf_instance_id": config.daily_instance_id(model, experiment),
                "source": f"OPeNDAP, {OPENDAP_HOST}", "downloaded_on": date.today().isoformat()}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ds.to_netcdf(out_path)
    print(f"[ok]   {out_path.name}  cell: {float(ds.lat):.2f}N {float(ds.lon):.2f}E")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="re-download existing files")
    args = parser.parse_args()
    failures = []
    for model, experiment in config.CMIP6_DATASETS:
        try:
            download_one(model, experiment, args.force)
        except Exception as err:  # keep going: report all failures at the end
            failures.append(f"{model} {experiment}: {err}")
    if failures:
        sys.exit("\nFailures (re-run the script, finished files are kept):\n  " + "\n  ".join(failures))


if __name__ == "__main__":
    main()
