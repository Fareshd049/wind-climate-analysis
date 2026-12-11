"""Download ERA5 data from the Copernicus Climate Data Store (CDS).

Three small products:
  monthly : monthly means of 10 m wind speed (si10) and u10/v10, North Sea, 1995-2014
  mask    : land-sea mask over the same area (used to keep ocean cells only)
  hourly  : hourly u/v at 10 m and 100 m at the Dogger Bank grid point, 1995-2014,
            from the point time-series dataset (whole period in one request)

Requirements: a CDS account, the licences of the datasets accepted on the CDS
website, and your API key in ~/.cdsapirc (see data/README.md).

Usage (from the project root):
    python scripts/download_era5.py monthly mask hourly
    python scripts/download_era5.py hourly --dry-run   # print requests, send nothing
"""

import argparse
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import config  # noqa: E402

MONTHS = [f"{m:02d}" for m in range(1, 13)]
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


def hourly_request() -> tuple:
    # Point time-series dataset: data stored per location, so a 20-year hourly
    # series at one point is a cheap single request (CDS cost 4 / limit 760),
    # whereas the gridded dataset must read whole global fields for every hour.
    # The location snaps to the 0.25 deg ERA5 grid; 54.75N, 2.0E is a grid point.
    p = config.DOGGER_BANK
    start, end = config.HIST_PERIOD
    return "reanalysis-era5-single-levels-timeseries", {
        "variable": ["10m_u_component_of_wind", "10m_v_component_of_wind",
                     "100m_u_component_of_wind", "100m_v_component_of_wind"],
        "location": {"longitude": p["lon"], "latitude": p["lat"]},
        "date": [f"{start}-01-01/{end}-12-31"],
        "data_format": "netcdf",
    }


def build_jobs(products: list) -> list:
    """List of (dataset, request, output_path) for the requested products."""
    jobs = []
    if "monthly" in products:
        jobs.append((*monthly_request(), config.ERA5_MONTHLY_FILE))
    if "mask" in products:
        jobs.append((*mask_request(), config.ERA5_LSM_FILE))
    if "hourly" in products:
        jobs.append((*hourly_request(), config.ERA5_HOURLY_FILE))
    return jobs


def unzip_if_needed(path: Path) -> None:
    """Some CDS products arrive as a zip even when NetCDF is asked: extract it."""
    if not zipfile.is_zipfile(path):
        return
    with zipfile.ZipFile(path) as archive:
        nc_members = [m for m in archive.namelist() if m.endswith(".nc")]
        if len(nc_members) != 1:
            raise ValueError(f"{path.name}: expected one .nc in the zip, found {archive.namelist()}")
        data = archive.read(nc_members[0])
    path.write_bytes(data)
    print(f"[unzip] {path.name} extracted from zip archive")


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
        # Download to a temporary name first: an interrupted download never
        # leaves a truncated file that would later be skipped as "existing".
        tmp_path = out_path.with_suffix(".part")
        client.retrieve(dataset, request).download(str(tmp_path))
        unzip_if_needed(tmp_path)
        tmp_path.replace(out_path)
        print(f"[ok] {out_path.name}")


if __name__ == "__main__":
    main()
