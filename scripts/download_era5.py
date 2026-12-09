"""Download ERA5 data from the Copernicus Climate Data Store (CDS).

Three small products:
  monthly : monthly means of 10 m wind speed (si10) and u10/v10, North Sea, 1995-2014
  mask    : land-sea mask over the same area (used to keep ocean cells only)
  hourly  : hourly u/v at 10 m and 100 m at the Dogger Bank grid point, 1995-2014
            (one request per year, to stay below the CDS request-size limit)

Requirements: a CDS account, the ERA5 licence accepted on the CDS website, and
your API key in ~/.cdsapirc (see data/README.md).

Usage (from the project root):
    python scripts/download_era5.py monthly mask hourly
    python scripts/download_era5.py hourly --dry-run   # print requests, send nothing
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import config  # noqa: E402

MONTHS = [f"{m:02d}" for m in range(1, 13)]
DAYS = [f"{d:02d}" for d in range(1, 32)]  # the CDS ignores non-existent dates
HOURS = [f"{h:02d}:00" for h in range(24)]
HIST_YEARS = [str(y) for y in range(config.HIST_PERIOD[0], config.HIST_PERIOD[1] + 1)]


def north_sea_area() -> list:
    """CDS 'area' order is [North, West, South, East], with the download margin."""
    r, m = config.REGION, config.DOWNLOAD_MARGIN_DEG
    return [r["lat_max"] + m, r["lon_min"] - m, r["lat_min"] - m, r["lon_max"] + m]


def monthly_request() -> tuple:
    # 'monthly_averaged_reanalysis' of 10m_wind_speed = mean of hourly speeds
    # (the quantity comparable with CMIP6 sfcWind). u10/v10 monthly means are
    # downloaded only to show that |mean vector| < mean speed.
    return "reanalysis-era5-single-levels-monthly-means", {
        "product_type": ["monthly_averaged_reanalysis"],
        "variable": ["10m_wind_speed", "10m_u_component_of_wind", "10m_v_component_of_wind"],
        "year": HIST_YEARS,
        "month": MONTHS,
        "time": ["00:00"],
        "area": north_sea_area(),
        "data_format": "netcdf",
        "download_format": "unarchived",
    }


def mask_request() -> tuple:
    # The land-sea mask is time-invariant: a single time step is enough.
    return "reanalysis-era5-single-levels", {
        "product_type": ["reanalysis"],
        "variable": ["land_sea_mask"],
        "year": ["2000"], "month": ["01"], "day": ["01"], "time": ["00:00"],
        "area": north_sea_area(),
        "data_format": "netcdf",
        "download_format": "unarchived",
    }


def hourly_request(year: str) -> tuple:
    p = config.DOGGER_BANK
    # North = South and West = East: the CDS returns the single nearest grid point.
    return "reanalysis-era5-single-levels", {
        "product_type": ["reanalysis"],
        "variable": ["10m_u_component_of_wind", "10m_v_component_of_wind",
                     "100m_u_component_of_wind", "100m_v_component_of_wind"],
        "year": [year], "month": MONTHS, "day": DAYS, "time": HOURS,
        "area": [p["lat"], p["lon"], p["lat"], p["lon"]],
        "data_format": "netcdf",
        "download_format": "unarchived",
    }


def build_jobs(products: list) -> list:
    """List of (dataset, request, output_path) for the requested products."""
    jobs = []
    if "monthly" in products:
        jobs.append((*monthly_request(), config.ERA5_MONTHLY_FILE))
    if "mask" in products:
        jobs.append((*mask_request(), config.ERA5_LSM_FILE))
    if "hourly" in products:
        for year in HIST_YEARS:
            out = config.ERA5_HOURLY_DIR / f"era5_hourly_wind_doggerbank_{year}.nc"
            jobs.append((*hourly_request(year), out))
    return jobs


def get_client():
    try:
        import cdsapi
        return cdsapi.Client()
    except Exception as err:
        sys.exit(
            f"Could not create the CDS client ({err}).\n"
            "Check that ~/.cdsapirc exists with your 'url' and 'key', and that you "
            "accepted the ERA5 licence on the CDS website (see data/README.md)."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("products", nargs="+", choices=["monthly", "mask", "hourly"])
    parser.add_argument("--dry-run", action="store_true", help="print requests without sending them")
    parser.add_argument("--force", action="store_true", help="re-download existing files")
    args = parser.parse_args()

    jobs = build_jobs(args.products)
    client = None if args.dry_run else get_client()

    for dataset, request, out_path in jobs:
        if out_path.exists() and not args.force:
            print(f"[skip] {out_path.name} already exists")
            continue
        if args.dry_run:
            print(f"[dry-run] {dataset} -> {out_path.name}\n          {request}")
            continue
        out_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"[request] {dataset} -> {out_path.name} (may wait in the CDS queue)")
        client.retrieve(dataset, request).download(str(out_path))
        print(f"[ok] {out_path.name}")


if __name__ == "__main__":
    main()
