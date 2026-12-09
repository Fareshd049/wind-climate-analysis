"""Download the North Sea subset of CMIP6 monthly sfcWind from Pangeo (Google Cloud).

Only the region (+ margin) and the analysis period are read: Zarr stores are
split into chunks, so the rest of the global dataset is never transferred.

Usage (from the project root):
    python scripts/download_cmip6.py            # all models, skip existing files
    python scripts/download_cmip6.py --force    # re-download everything
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import config  # noqa: E402
from src.preprocessing import subset_region  # noqa: E402


def download_one(model: str, experiment: str, force: bool = False) -> Path:
    out_path = config.cmip6_file_path(model, experiment)
    if out_path.exists() and not force:
        print(f"[skip] {out_path.name} already exists")
        return out_path

    instance_id = config.CMIP6_DATASETS[(model, experiment)]
    store = config.pangeo_store_path(instance_id)
    print(f"[open] {store}")
    # token='anon': public bucket, no Google account needed.
    ds = xr.open_zarr(store, consolidated=True, storage_options={"token": "anon"})

    start, end = config.EXPERIMENTS[experiment]
    ds = ds.sel(time=slice(f"{start}-01-01", f"{end}-12-31"))
    ds = subset_region(ds, config.REGION, margin=config.DOWNLOAD_MARGIN_DEG)

    # Keep only the variable (plus its scalar 'height' coordinate). Cell-bound
    # variables are dropped: they would be inconsistent after the longitude shift
    # and are not used (bilinear regridding needs cell centres only).
    ds = ds[[config.VARIABLE]]

    # --- Validation before writing ---------------------------------------
    n_expected = (end - start + 1) * 12
    if ds.sizes["time"] != n_expected:
        raise ValueError(f"{model} {experiment}: {ds.sizes['time']} months, expected {n_expected}")
    units = ds[config.VARIABLE].attrs.get("units")
    if units != "m s-1":
        raise ValueError(f"{model} {experiment}: unexpected units '{units}'")

    ds.attrs.update({
        "esgf_instance_id": instance_id,
        "source_store": store,
        "subset": f"region={config.REGION}, margin={config.DOWNLOAD_MARGIN_DEG} deg, years={start}-{end}",
        "downloaded_on": date.today().isoformat(),
    })
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ds.load().to_netcdf(out_path)
    print(f"[ok]   {out_path.name}  dims={dict(ds.sizes)}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="re-download existing files")
    args = parser.parse_args()

    failures = []
    for model, experiment in config.CMIP6_DATASETS:
        try:
            download_one(model, experiment, force=args.force)
        except Exception as err:  # keep going: report all failures at the end
            failures.append(f"{model} {experiment}: {err}")
    if failures:
        print("\nFailures (see ESGF fallback in data/README.md):\n  " + "\n  ".join(failures))
        sys.exit(1)


if __name__ == "__main__":
    main()
