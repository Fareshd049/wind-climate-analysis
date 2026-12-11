"""Single place for every analysis choice: region, periods, models, paths.

Changing a value here changes it everywhere (download scripts, notebooks, tests).
"""

from pathlib import Path

# --- Paths ------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_ERA5_DIR = DATA_DIR / "raw" / "era5"
RAW_CMIP6_DIR = DATA_DIR / "raw" / "cmip6"
PROCESSED_DIR = DATA_DIR / "processed"
FIGURES_DIR = PROJECT_ROOT / "figures"

# --- Study region: North Sea ------------------------------------------------
# Longitudes in the -180..180 convention (the region crosses the Greenwich meridian).
REGION = {"lat_min": 50.0, "lat_max": 62.0, "lon_min": -5.0, "lon_max": 10.0}

# Extra border downloaded around the region, so that interpolation onto the
# common grid still has neighbouring points at the edges. 3 degrees covers
# the coarsest model grid (IPSL-CM6A-LR, 2.5 degrees in longitude).
DOWNLOAD_MARGIN_DEG = 3.0

# --- Offshore point for wind-energy indicators (notebook 04) ----------------
# Approximate centre of the Dogger Bank area (central North Sea).
DOGGER_BANK = {"lat": 54.75, "lon": 2.0}

# --- Periods (inclusive years) ----------------------------------------------
HIST_PERIOD = (1995, 2014)    # inside CMIP6 'historical' (which ends in 2014)
FUTURE_PERIOD = (2041, 2060)  # inside CMIP6 'ssp245' (which starts in 2015)

# --- CMIP6 selection --------------------------------------------------------
# One member per model: inter-model spread only, not internal variability.
MODELS = ["EC-Earth3", "MPI-ESM1-2-HR", "IPSL-CM6A-LR"]
MEMBER = "r1i1p1f1"
VARIABLE = "sfcWind"          # near-surface (10 m) wind speed, m s-1
TABLE = "Amon"                # monthly means
EXPERIMENTS = {"historical": HIST_PERIOD, "ssp245": FUTURE_PERIOD}

# Exact dataset versions, verified on ESGF and in the Pangeo catalogue (Dec 2026).
# These ESGF "instance_id"s pin the data version: same IDs => same data.
# Note: MPI-ESM1-2-HR ssp245 was published by DKRZ, not MPI-M.
CMIP6_DATASETS = {
    ("EC-Earth3", "historical"): "CMIP6.CMIP.EC-Earth-Consortium.EC-Earth3.historical.r1i1p1f1.Amon.sfcWind.gr.v20200310",
    ("EC-Earth3", "ssp245"): "CMIP6.ScenarioMIP.EC-Earth-Consortium.EC-Earth3.ssp245.r1i1p1f1.Amon.sfcWind.gr.v20200310",
    ("MPI-ESM1-2-HR", "historical"): "CMIP6.CMIP.MPI-M.MPI-ESM1-2-HR.historical.r1i1p1f1.Amon.sfcWind.gn.v20190710",
    ("MPI-ESM1-2-HR", "ssp245"): "CMIP6.ScenarioMIP.DKRZ.MPI-ESM1-2-HR.ssp245.r1i1p1f1.Amon.sfcWind.gn.v20190710",
    ("IPSL-CM6A-LR", "historical"): "CMIP6.CMIP.IPSL.IPSL-CM6A-LR.historical.r1i1p1f1.Amon.sfcWind.gr.v20180803",
    ("IPSL-CM6A-LR", "ssp245"): "CMIP6.ScenarioMIP.IPSL.IPSL-CM6A-LR.ssp245.r1i1p1f1.Amon.sfcWind.gr.v20190119",
}

# Pangeo public bucket: the Zarr store path is the instance_id with '.' -> '/'.
PANGEO_BUCKET = "gs://cmip6"


def pangeo_store_path(instance_id: str) -> str:
    """Return the Pangeo Google Cloud Zarr path for an ESGF instance_id."""
    return f"{PANGEO_BUCKET}/{instance_id.replace('.', '/')}/"


def cmip6_file_path(model: str, experiment: str) -> Path:
    """Local NetCDF file holding the North Sea subset of one model/experiment."""
    start, end = EXPERIMENTS[experiment]
    return RAW_CMIP6_DIR / f"{VARIABLE}_{TABLE}_{model}_{experiment}_{MEMBER}_{start}-{end}_northsea.nc"


# --- ERA5 local files ---------------------------------------------------------
ERA5_MONTHLY_FILE = RAW_ERA5_DIR / "era5_monthly_wind10m_northsea_1995-2014.nc"
ERA5_LSM_FILE = RAW_ERA5_DIR / "era5_land_sea_mask_northsea.nc"
ERA5_HOURLY_FILE = RAW_ERA5_DIR / "era5_hourly_wind_doggerbank_1995-2014.nc"

# --- Physical constants -----------------------------------------------------
AIR_DENSITY = 1.225  # kg m-3, standard sea-level air density (stated assumption)

# --- Pipeline outputs (step 2) ------------------------------------------------
RESULTS_DIR = PROJECT_ROOT / "results"          # small CSV tables, versioned
MONTHLY_FILES = {                               # regridded, masked monthly fields
    "historical": PROCESSED_DIR / "monthly_wind_historical.nc",
    "ssp245": PROCESSED_DIR / "monthly_wind_ssp245.nc",
}
MAPS_FILE = RESULTS_DIR / "seasonal_maps.nc"    # small (< 1 MB), versioned for the dashboard
REFERENCE = "ERA5"
ENSEMBLE = "Ensemble mean"
SEASONS = {
    "Annual": list(range(1, 13)),
    "DJF": [12, 1, 2], "MAM": [3, 4, 5], "JJA": [6, 7, 8], "SON": [9, 10, 11],
}
# Cells farther than this from any coast form the "open sea" sensitivity check.
OPEN_SEA_KM = 100.0

# --- Wind resource at Dogger Bank (step 3) --------------------------------------
HUB_HEIGHT_M = 100.0
SHEAR_EXPONENT = 0.11     # power law, usual value for open sea in neutral conditions
# Low-wind episode: daily-mean 100 m wind below 5 m/s for at least 2 days in a row.
# Typical turbines start around 3-4 m/s and produce very little at 5 m/s.
LOW_WIND_THRESHOLD = 5.0  # m/s at 100 m
LOW_WIND_MIN_DAYS = 2


def daily_instance_id(model: str, experiment: str) -> str:
    """Same dataset version as the monthly one, in the 'day' table."""
    return CMIP6_DATASETS[(model, experiment)].replace(".Amon.", ".day.")


def cmip6_daily_path(model: str, experiment: str) -> Path:
    """Local daily series of one model at the grid cell nearest to Dogger Bank."""
    start, end = EXPERIMENTS[experiment]
    return RAW_CMIP6_DIR / f"{VARIABLE}_day_{model}_{experiment}_{MEMBER}_{start}-{end}_doggerbank.nc"
