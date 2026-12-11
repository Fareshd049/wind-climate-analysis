# WindClimate – Climate Model Evaluation and Future Wind Resource Analysis

How well do three CMIP6 climate models reproduce North Sea wind, compared with the ERA5 reanalysis, and what do they suggest for the middle of the century?

**In short**

- The models are within about 0.5 m/s of ERA5 on average. Most of the large errors are near the coast.
- **There is no robust future change.** One model projects a weaker wind (−2.5 %), the two others no change.
- At Dogger Bank, a speed error of 5 to 7 % becomes an error of 26 to 32 % in wind power density. Raw model wind should not feed an energy estimate.

![Maps of the projected change in annual mean wind speed for the three models and their mean](figures/03_change_maps_annual.png)

*Projected change in annual mean 10 m wind, 2041–2060 minus 1995–2014. Blue is weaker wind, red is stronger. EC-Earth3 weakens everywhere, while the two others mix both signs. Dots mark where the models disagree on the sign.*

## Run it

The dashboard only needs the small files in `results/`, which are in the repository:

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run app.py
```

To reproduce everything from the raw data, with the environment activated:

```bash
python scripts/download_cmip6.py                      # monthly fields, about 1 min
python scripts/download_cmip6_daily.py                # daily series at one point, about 15 min
python scripts/download_era5.py monthly mask hourly   # needs a free CDS account, see data/README.md
python scripts/check_data.py

python scripts/run_pipeline.py         # monthly maps and scores   -> results/
python scripts/run_wind_resource.py    # wind resource at one point -> results/
python scripts/make_figures.py         # -> figures/
pytest
```

Then open the notebooks in order with `jupyter lab`. Notebook 01 needs the raw data; 02 to 04 only need `results/`. If a notebook reports `No module named 'xarray'`, Jupyter is using another Python: activate `.venv` first, or select it as the kernel. Developed with Python 3.10 on Windows.

## Data

| Dataset | Use | Resolution |
|---|---|---|
| ERA5 monthly means | reference for the maps and scores | 0.25° |
| ERA5 hourly, Dogger Bank (54.75°N, 2.0°E) | actual wind resource, 10 m and 100 m | 1 point, 175 320 hours |
| CMIP6 monthly `sfcWind` | evaluation and future change | 0.7° (EC-Earth3), 0.94° (MPI-ESM1-2-HR), 1.27° × 2.5° (IPSL-CM6A-LR) |
| CMIP6 daily `sfcWind` | wind distribution at Dogger Bank | nearest cell of each model |

Historical period 1995–2014, future period 2041–2060 under SSP2-4.5, one run per model (`r1i1p1f1`). Dataset versions are pinned in [`src/config.py`](src/config.py). Access details are in [`data/README.md`](data/README.md).

ERA5 is a reanalysis: a model constrained by observations. It is a strong reference, not a direct measurement.

## Method

**Monthly analysis, North Sea (50–62°N, 5°W–10°E)**

1. Align dates and longitudes, and interpolate the models (bilinear) onto the ERA5 grid. This adds points, not detail.
2. Keep sea cells only, from the ERA5 land-sea mask. Lakes, the Irish Sea and the Bristol Channel are excluded.
3. Compute means weighted by cell area and month length, then bias, RMSE, pattern correlation and spatial contrast. Scores are repeated for the open sea, more than 100 km from land.
4. Compare each model's future with its own past. The 95 % interval is a Welch test on yearly means.

**Resource analysis, Dogger Bank (kept separate)**

1. Compute speed hour by hour from u and v, *before* any averaging.
2. Compare daily CMIP6 with ERA5 **averaged to daily means**. Hourly ERA5 describes the actual resource.
3. Extrapolate 10 m wind to 100 m with a power law, exponent 0.11, checked against ERA5 wind at 100 m.
4. Fit a Weibull law, and compute percentiles, power density (`0.5 × 1.225 × E[V³]`) and low-wind episodes (daily wind below 5 m/s for at least 2 days).

## Results

### Historical evaluation, 1995–2014, annual mean

| Model | Bias (m/s) | RMSE (m/s) | Pattern correlation | RMSE, open sea (m/s) |
|---|---|---|---|---|
| EC-Earth3 | +0.24 | 0.51 | 0.87 | 0.42 |
| MPI-ESM1-2-HR | −0.21 | 0.74 | 0.80 | 0.36 |
| IPSL-CM6A-LR | −0.54 | 0.77 | 0.77 | 0.41 |

![Maps of ERA5 mean wind speed and the bias of each model](figures/01_bias_maps_annual.png)

*ERA5 annual mean wind (left), then each model minus ERA5. Red means the model is too windy, blue not windy enough.*

- **Coastal errors dominate.** Coarse cells mix land and sea, which slows the wind.
- **The seasonal cycle has the right timing** (correlation 0.96 to 0.98) but too much contrast: 4.1 to 4.6 m/s between the windiest and calmest months, against 3.5 m/s in ERA5 (figure below).
- **Month-by-month anomalies are not correlated with ERA5, as expected.** Climate models do not follow the weather of individual years.

![Seasonal cycle of wind speed in ERA5 and the three models](figures/02_seasonal_cycle.png)

*Mean 10 m wind over the North Sea for each calendar month, 1995–2014. EC-Earth3 is too windy in winter; MPI-ESM1-2-HR and IPSL-CM6A-LR are too calm from May to August.*

### Future change, regional annual mean

| Model | Change (m/s) | Change (%) | 95 % interval (m/s) |
|---|---|---|---|
| EC-Earth3 | −0.20 | −2.5 | −0.33 to −0.08 |
| MPI-ESM1-2-HR | +0.01 | +0.1 | −0.17 to +0.18 |
| IPSL-CM6A-LR | +0.01 | +0.1 | −0.16 to +0.18 |

The ensemble mean is −0.06 m/s, with an inter-model standard deviation of 0.12 m/s. The decrease comes from one model and is not a consensus. Summer is the only season where the three models agree on the sign (−0.06 to −0.14 m/s), and none of those changes is significant.

![Regional wind change by season with 95 % intervals](figures/04_change_by_season.png)

*Regional change by season (DJF is winter, JJA is summer). An interval that crosses zero means the change cannot be told apart from year-to-year variability. Only EC-Earth3 stands out, in the annual mean and in winter.*

### Wind resource at Dogger Bank

| ERA5 at 100 m, 1995–2014 | Mean (m/s) | Weibull k | Weibull c (m/s) | P50 / P90 / P99 (m/s) | Power density (W/m²) |
|---|---|---|---|---|---|
| Hourly (actual resource) | 9.74 | 2.21 | 10.99 | 9.4 / 16.0 / 21.5 | 979 |
| Daily means | 9.74 | 2.57 | 10.99 | 9.4 / 15.3 / 19.8 | 880 |

- **Daily averaging** hides 10 % of the power density and makes the wind look steadier.
- **Extrapolation to 100 m** gives +0.44 m/s bias (+4.5 %), 0.93 m/s RMSE and +8.5 % in power density against ERA5. An exponent of 0.09 would match the means. It also finds too few low-wind days: 9.6 % instead of 12.6 %.

Percentiles are those of wind speed: P90 is exceeded 10 % of the time. Energy-yield reports usually use "P90" the other way round.

Daily wind, extrapolated to 100 m, for ERA5 and the models:

| Source | k | c (m/s) | Power density (W/m²) | Against ERA5 | Change by 2041–2060 | 95 % interval (W/m²) | Low-wind days per year, past → future |
|---|---|---|---|---|---|---|---|
| ERA5 | 2.72 | 11.5 | 968 | | | | 35 |
| EC-Earth3 | 2.48 | 12.3 | 1280 | +32 % | −7.5 % | −174 to −19 | 31 → 35 |
| MPI-ESM1-2-HR | 2.45 | 12.1 | 1223 | +26 % | +4.0 % | −56 to +152 | 37 → 36 |
| IPSL-CM6A-LR | 2.57 | 11.4 | 983 | +2 % | +5.1 % | −26 to +126 | 40 → 38 |

![Weibull distributions at Dogger Bank](figures/05_weibull_dogger_bank.png)

*Left: ERA5 wind at 100 m; daily averaging narrows the distribution. Right: daily wind extrapolated to 100 m; EC-Earth3 and MPI-ESM1-2-HR have too many strong-wind days, which explains their high power density.*

Power density grows with the cube of speed, so small differences in wind are amplified. The models disagree on the sign of the change here too.

![Change in mean speed, power density and low-wind days at Dogger Bank](figures/06_resource_change_dogger_bank.png)

*Change at Dogger Bank by 2041–2060, with 95 % intervals. Only the EC-Earth3 decreases in speed and power density exclude zero. No change in low-wind days is significant.*

## Conclusion

The three models give a realistic picture of North Sea wind away from the coast, with biases at least comparable to their projected changes. Under SSP2-4.5, they show no common signal by mid-century. These results do not support planning on either a stronger or a weaker wind resource; they support testing a range of outcomes.

## Limitations

- **Three models, one run each.** The spread is a glimpse of model uncertainty, not the CMIP6 range. A 20-year difference may also be a slow natural fluctuation.
- **One scenario.** Scenario uncertainty is not sampled.
- **The intervals cover year-to-year variability only**, and 15 model-season tests make one chance detection plausible.
- **ERA5 is the only reference.** No mast, buoy or lidar measurement is used.
- **The extrapolation to 100 m is simple.** A fixed exponent ignores atmospheric stability.
- **Model cells are not exactly at Dogger Bank.** The EC-Earth3 cell is about 40 km away.
- **Power density is not production.** Production needs a turbine power curve, wake losses and availability.

## Scientific background

- **North Atlantic Oscillation (NAO).** A pressure seesaw between Iceland and the Azores. Its positive phase brings stronger westerly winds to northern Europe in winter.
- **Jet stream and storm track.** North Sea winter wind depends on where Atlantic storms travel. Models differ on how this path shifts, which is one reason their wind projections differ.
- **Trend or decadal variability?** Wind over land declined from about the 1980s ("stilling") and partly recovered after about 2010. A 20-year window can catch such a swing and make it look like a trend.
- **Extremes.** Design winds, such as the 50-year wind, use extreme-value laws (GEV, or its Gumbel special case) fitted to yearly maxima. P99 is not a design wind.
- **Wind droughts.** Long calm spells over a wide area stress a power system even if the yearly mean is high.
- **North Sea and Mediterranean.** The North Sea is driven by Atlantic storms. Mediterranean wind is more local and shaped by relief (Mistral, Tramontane), so coarse models represent it less well.
- **Downscaling and bias correction.** Downscaling adds spatial detail, with a regional model or statistics. Bias correction adjusts the distribution to a reference. They solve different problems and are often combined.

## Possible extensions

- More models and several runs per model, to separate model uncertainty from natural variability.
- Bias correction (for example quantile mapping) before computing power density.
- Other scenarios, and validation against offshore measurements.
- **CMIP7**, the next generation of coordinated simulations. The pipeline could read it by adding dataset identifiers in `src/config.py`, after checking variable names and file conventions.

## Repository

```
app.py         interactive dashboard (Streamlit)
src/           reusable functions: config, loading, preprocessing, metrics, wind energy, plots
scripts/       downloads, data checks, the two analyses, figures
notebooks/     four short notebooks that read the results and explain them
results/       tables (CSV) and seasonal maps (NetCDF, 0.5 MB)
figures/       exported figures
tests/         four tests on synthetic cases with known answers
data/          download instructions; raw data are not versioned
```

Derived from ERA5 (Copernicus Climate Change Service) and CMIP6 (EC-Earth Consortium, MPI-M, DKRZ, IPSL). Neither the European Commission nor ECMWF is responsible for any use of this information.
