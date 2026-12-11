"""Check that every downloaded file opens and has the expected content.

Prints dimensions, time range, calendar, units and missing values, and flags
problems. Files not yet downloaded are reported, not treated as errors.

Usage (from the project root):
    python scripts/check_data.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import config, data_loader  # noqa: E402

N_HIST_MONTHS = (config.HIST_PERIOD[1] - config.HIST_PERIOD[0] + 1) * 12


def report(summary: dict, problems: list) -> None:
    print(f"\n=== {summary.pop('name')} ===")
    for key, value in summary.items():
        print(f"  {key}: {value}")
    for p in problems:
        print(f"  !! {p}")


def check_wind_vars(summary: dict, variables: list) -> list:
    problems = []
    for var in variables:
        info = summary.get(var)
        if info is None:
            problems.append(f"variable '{var}' missing")
        elif info["units"] not in ("m s-1", "m s**-1"):
            problems.append(f"{var}: unexpected units {info['units']}")
        elif info["n_missing"] > 0:
            problems.append(f"{var}: {info['n_missing']} missing values")
    return problems


def main() -> None:
    n_problems, n_missing_files = 0, 0

    checks = []
    for model, experiment in config.CMIP6_DATASETS:
        start, end = config.EXPERIMENTS[experiment]
        checks.append((f"CMIP6 {model} {experiment}",
                       lambda m=model, e=experiment: data_loader.open_cmip6(m, e),
                       [config.VARIABLE], (end - start + 1) * 12))
    for model, experiment in config.CMIP6_DATASETS:
        checks.append((f"CMIP6 daily {model} {experiment} (Dogger Bank)",
                       lambda m=model, e=experiment: data_loader.open_cmip6_daily(m, e),
                       [config.VARIABLE], 7305))  # days in 20 years with 5 leap years
    checks.append(("ERA5 monthly", data_loader.open_era5_monthly, ["si10", "u10", "v10"], N_HIST_MONTHS))
    checks.append(("ERA5 hourly Dogger Bank", data_loader.open_era5_hourly_point,
                   ["u10", "v10", "u100", "v100"], None))

    for name, opener, variables, n_steps in checks:
        try:
            ds = opener()
        except FileNotFoundError as err:
            print(f"\n=== {name} ===\n  not downloaded yet ({err})")
            n_missing_files += 1
            continue
        summary = data_loader.describe(ds, name)
        problems = check_wind_vars(summary, variables)
        if n_steps is not None and ds.sizes["time"] != n_steps:
            problems.append(f"{ds.sizes['time']} time steps, expected {n_steps}")
        if name.startswith("ERA5 hourly"):
            years = config.HIST_PERIOD[1] - config.HIST_PERIOD[0] + 1
            n_hours = int((ds.time[-1] - ds.time[0]) / 3.6e12) + 1  # ns -> hours
            if ds.sizes["time"] < years * 8760 or ds.sizes["time"] != n_hours:
                problems.append(f"{ds.sizes['time']} hours: series incomplete or with gaps")
            if "lat" in ds.variables and "lon" in ds.variables:
                summary["grid_point"] = (float(ds["lat"]), float(ds["lon"]))
        report(summary, problems)
        n_problems += len(problems)

    try:
        lsm = data_loader.open_era5_land_sea_mask()
        print(f"\n=== ERA5 land-sea mask ===\n  dims: {dict(lsm.sizes)}  "
              f"ocean cells (lsm < 0.5): {int((lsm < 0.5).sum())}")
    except FileNotFoundError:
        print("\n=== ERA5 land-sea mask ===\n  not downloaded yet")
        n_missing_files += 1

    print(f"\nSummary: {n_problems} problem(s), {n_missing_files} dataset(s) not downloaded yet.")
    sys.exit(1 if n_problems else 0)


if __name__ == "__main__":
    main()
