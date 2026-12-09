# WindClimate – Climate Model Evaluation and Future Wind Resource Analysis

> Work in progress. Sections marked *(to do)* will be completed as the analysis progresses.

## Research question

How well do CMIP6 climate models reproduce historical wind conditions compared
with ERA5, and what do they suggest about future wind-climate changes and
associated uncertainties?

## Configuration

| Item | Choice |
|---|---|
| Region | North Sea, 50–62°N, 5°W–10°E (ocean cells only, ERA5 land-sea mask) |
| Reference | ERA5 reanalysis (Copernicus CDS) |
| Models | EC-Earth3, MPI-ESM1-2-HR, IPSL-CM6A-LR (member `r1i1p1f1`) |
| Variable | Near-surface (10 m) wind speed, `sfcWind` |
| Periods | Historical 1995–2014, future 2041–2060 |
| Scenario | SSP2-4.5 |
| Climate comparisons | Monthly data on a common grid |
| Wind-energy indicators | Hourly ERA5 at one offshore point (Dogger Bank), 10 m and 100 m |

Three models are a small sample of CMIP6: their spread gives only a limited view of
model uncertainty.

## Repository structure

```
data/          download instructions (data files themselves are not versioned)
scripts/       data download and data checks
src/           reusable functions (loading, preprocessing, metrics, plots)
notebooks/     analysis, to be run in order 01 → 04
tests/         a few unit tests of key calculations
figures/       exported figures
```

## Reproduce

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt

python scripts/download_cmip6.py
python scripts/download_era5.py monthly mask hourly   # needs a CDS account, see data/README.md
python scripts/check_data.py
```

## Scientific motivation *(to do)*
## Methodology *(to do)*
## Key results *(to do)*
## Limitations *(to do)*
## Extensions, including CMIP7 *(to do)*
