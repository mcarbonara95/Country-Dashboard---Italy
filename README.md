# Italy Macro Monitor

**Question:** Can Italy sustain its public debt, and how does its economy compare with the euro area?

A static dashboard (`index.html`) that charts 7 indicators for Italy against the euro area (EA21),
refreshed every 6 months (1 Jan and 1 Jul) by GitHub Actions straight from primary sources (Eurostat and the European Central Bank).

| # | Indicator | Source | Frequency | Units / transformation |
|---|---|---|---|---|
| 1 | Government gross debt | Eurostat `gov_10q_ggdebt` | Quarterly | % of GDP, as published |
| 2 | Interest–growth differential (r − g) | Derived: ECB `IRS` + Eurostat `namq_10_gdp` | Quarterly | 10Y yield (quarterly average) minus nominal GDP growth y/y, pp |
| 3 | 10Y spread vs. Germany (IT, FR, ES) | ECB Data Portal `IRS` | Monthly | (country 10Y − DE 10Y) × 100, bp |
| 4 | Real GDP growth | Eurostat `namq_10_gdp` | Quarterly | % y/y, chain-linked volumes, SCA |
| 5 | HICP inflation | Eurostat `prc_hicp_minr` | Monthly | % y/y, as published |
| 6 | Unemployment rate | Eurostat `une_rt_m` | Monthly | % of labour force, SA |
| 7 | EUR/USD | ECB Data Portal `EXR` | Daily | USD per 1 EUR (higher = stronger euro) |

Sample period: 2015 to latest.

## How it works

- `scripts/fetch_data.py`: pulls every series from the Eurostat and ECB APIs (Python standard library only) and writes `data/data.json`,
  including `last_refresh_utc` and each series' latest observation. Appends one line per run to `logs/refresh_log.csv`.
- `scripts/verify_data.py`: re-queries the latest Italy observation of each series through a different API route,
  compares it with the dashboard value, and writes `VERIFICATION.md`.
- `.github/workflows/refresh.yml`: runs both scripts at 06:00 UTC on 1 January and 1 July (and on demand from the Actions tab), then commits the results.
- GitHub Pages serves `index.html`, which reads `data/data.json` and draws the charts with Chart.js.

## Run locally

```
python scripts/fetch_data.py
python scripts/verify_data.py
python -m http.server 8000   # then open http://localhost:8000
```
