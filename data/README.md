# Data

No raw data file is stored in this repository (only small derived results, in `results/`). `data/raw/` and `data/processed/`
are ignored by Git and re-created by the download scripts. All choices
(region, periods, models, file names) come from [`src/config.py`](../src/config.py).

| Product | Source | Content | Approx. size |
|---|---|---|---|
| CMIP6 monthly `sfcWind` | Pangeo (Google Cloud Zarr) | 3 models × {historical 1995–2014, ssp245 2041–2060}, North Sea + 3° margin | < 5 MB |
| CMIP6 daily `sfcWind` | ESGF OPeNDAP | same models and periods, cell nearest to Dogger Bank | < 1 MB |
| ERA5 monthly means | Copernicus CDS | `si10`, `u10`, `v10`, North Sea + margin, 1995–2014 | ~ 20 MB |
| ERA5 land-sea mask | Copernicus CDS | `lsm`, same area, time-invariant | < 1 MB |
| ERA5 hourly point | Copernicus CDS, `reanalysis-era5-single-levels-timeseries` | `u10`, `v10`, `u100`, `v100` at Dogger Bank (54.75°N, 2.0°E), 1995–2014 | < 10 MB |

Region: 50–62°N, 5°W–10°E (downloaded with a 3° margin for regridding at the edges).

## 1. CMIP6 (no account needed)

```bash
python scripts/download_cmip6.py
```

The script reads the public Pangeo CMIP6 bucket on Google Cloud Storage
anonymously. Zarr stores are chunked, so only the region and the years needed
are transferred, not the global datasets.

Datasets used (ESGF `instance_id`, which also fixes the data version):

| Model | Experiment | ESGF instance_id | Grid |
|---|---|---|---|
| EC-Earth3 | historical | `CMIP6.CMIP.EC-Earth-Consortium.EC-Earth3.historical.r1i1p1f1.Amon.sfcWind.gr.v20200310` | `gr`, ~0.7° |
| EC-Earth3 | ssp245 | `CMIP6.ScenarioMIP.EC-Earth-Consortium.EC-Earth3.ssp245.r1i1p1f1.Amon.sfcWind.gr.v20200310` | `gr`, ~0.7° |
| MPI-ESM1-2-HR | historical | `CMIP6.CMIP.MPI-M.MPI-ESM1-2-HR.historical.r1i1p1f1.Amon.sfcWind.gn.v20190710` | `gn`, ~0.94° |
| MPI-ESM1-2-HR | ssp245 | `CMIP6.ScenarioMIP.DKRZ.MPI-ESM1-2-HR.ssp245.r1i1p1f1.Amon.sfcWind.gn.v20190710` | `gn`, ~0.94° |
| IPSL-CM6A-LR | historical | `CMIP6.CMIP.IPSL.IPSL-CM6A-LR.historical.r1i1p1f1.Amon.sfcWind.gr.v20180803` | `gr`, 1.27° × 2.5° |
| IPSL-CM6A-LR | ssp245 | `CMIP6.ScenarioMIP.IPSL.IPSL-CM6A-LR.ssp245.r1i1p1f1.Amon.sfcWind.gr.v20190119` | `gr`, 1.27° × 2.5° |

Naming: `sfcWind` = near-surface (10 m) wind speed in m s⁻¹; `Amon` = monthly
atmospheric table; `r1i1p1f1` = first realisation / initialisation / physics /
forcing variant; `gn` = native model grid, `gr` = regridded by the modelling centre.

### Daily series at Dogger Bank

```bash
python scripts/download_cmip6_daily.py
```

Same dataset versions, `day` table instead of `Amon`. Pangeo stores daily data in
chunks that hold the whole globe, so reading one point there would transfer about
10 GB. This script asks an ESGF server (OPeNDAP, `esgf-node.ornl.gov`) for the single
cell needed. It takes about 15 minutes, can be interrupted, and skips finished files.

### Fallback: ESGF

If Pangeo is unavailable, download the same datasets from ESGF:

1. Search the instance_ids above on an ESGF portal, e.g. the ORNL index
   (`https://esgf-node.ornl.gov`), or with the search API, for example:
   `https://esgf-node.ornl.gov/esgf-1-5-bridge?project=CMIP6&variable_id=sfcWind&table_id=Amon&source_id=EC-Earth3&experiment_id=historical&member_id=r1i1p1f1&type=Dataset&latest=true&format=application%2Fsolr%2Bjson`
2. Download only the NetCDF files whose time range covers 1995–2014
   (historical) or 2041–2060 (ssp245). These files are global.
3. Subset them to the region with `src.preprocessing.subset_region` and save
   them under the file names given by `config.cmip6_file_path`.

The ESGF federation was reorganised in 2025: some historical index nodes (DKRZ,
IPSL, CEDA `esg-search`) no longer answer at their old addresses.

## 2. ERA5 (CDS account needed)

One-time setup:

1. Create an account on the Copernicus Climate Data Store: <https://cds.climate.copernicus.eu>.
2. Accept the licences (bottom of each dataset's "Download" tab) of the three
   datasets used: `reanalysis-era5-single-levels-monthly-means`,
   `reanalysis-era5-single-levels` (land-sea mask) and
   `reanalysis-era5-single-levels-timeseries` (hourly point series, CC-BY licence).
3. Create the file `~/.cdsapirc` (on Windows: `C:\Users\<you>\.cdsapirc`) with
   your personal access token from your CDS profile page:

   ```
   url: https://cds.climate.copernicus.eu/api
   key: <your-personal-access-token>
   ```

   Never commit this file.

Download:

```bash
python scripts/download_era5.py monthly mask hourly --dry-run   # inspect requests
python scripts/download_era5.py monthly mask hourly
```

Requests may wait in the CDS queue for minutes or longer. Existing files are skipped,
so the command can safely be re-run after an interruption (downloads are written
to a `.part` file first, so an interrupted file is never mistaken for a complete one).

Why a separate dataset for the hourly point: requesting hourly data from the
gridded `reanalysis-era5-single-levels` dataset, even for one point, is costed
on whole fields and exceeds the CDS request limit for one year of 4 variables.
The `reanalysis-era5-single-levels-timeseries` dataset is stored per location:
the full 1995–2014 series of the 4 variables costs 4 units (limit 760), in one
request.

Important notes:

- **Monthly `10m_wind_speed` (`si10`)** is the monthly mean of hourly wind
  speeds, the same definition as CMIP6 `sfcWind`. A wind speed recomputed
  from monthly-mean `u10` and `v10` would be the magnitude of the mean wind
  vector, which is systematically lower.
- **Hourly data** are downloaded as u/v components; speed is computed hour by
  hour, before any averaging.
- Files from the new CDS use `valid_time` instead of `time` and may contain
  `expver`/`number` coordinates; `src/data_loader.py` harmonises them.

## 3. Check

```bash
python scripts/check_data.py
```

It prints dimensions, time range, calendar, units and missing values for each file.
