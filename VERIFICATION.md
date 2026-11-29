# Data verification

Run: **2026-11-29 21:49 UTC** · Dashboard data last refreshed: **2026-11-29T21:47:12Z**

Each row takes the latest Italy observation shown on the dashboard and compares it with the value returned by the original source through a *different* query route than the dashboard uses (Eurostat SDMX 2.1 CSV instead of JSON-stat; ECB SDMX-JSON instead of CSV). The "Source page" link opens the human-readable table at the source for a manual check.

| Series | Period | Dashboard | Source | Result | Source page |
|---|---|---|---|---|---|
| Real GDP growth, Italy (% y/y) | 2026-Q3 | 0.8 | 0.8 | **PASS** | [open](https://ec.europa.eu/eurostat/databrowser/view/namq_10_gdp/default/table) · [API](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/namq_10_gdp/Q.CLV_PCH_SM.SCA.B1GQ.IT?format=SDMX-CSV&startPeriod=2026-Q3&endPeriod=2026-Q3) |
| HICP inflation, Italy (% y/y) | 2026-10 | 5.6 | 5.6 | **PASS** | [open](https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_minr/default/table) · [API](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/prc_hicp_minr/M.RCH_A.TOTAL.IT?format=SDMX-CSV&startPeriod=2026-10&endPeriod=2026-10) |
| Unemployment rate, Italy (%) | 2026-09 | 6.3 | 6.3 | **PASS** | [open](https://ec.europa.eu/eurostat/databrowser/view/une_rt_m/default/table) · [API](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/une_rt_m/M.SA.TOTAL.PC_ACT.T.IT?format=SDMX-CSV&startPeriod=2026-09&endPeriod=2026-09) |
| Gov. debt, Italy (% of GDP) | 2026-Q2 | 139.9 | 139.9 | **PASS** | [open](https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table) · [API](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/gov_10q_ggdebt/Q.GD.S13.PC_GDP.IT?format=SDMX-CSV&startPeriod=2026-Q2&endPeriod=2026-Q2) |
| BTP–Bund spread (bp) | 2026-10 | 126.0 | 126 | **PASS** | [open](https://data.ecb.europa.eu/data/datasets/IRS/IRS.M.IT.L.L40.CI.0000.EUR.N.Z) · [API](https://data-api.ecb.europa.eu/service/data/IRS/M.IT.L.L40.CI.0000.EUR.N.Z?format=jsondata&startPeriod=2026-10&endPeriod=2026-10) |
| EUR/USD (USD per EUR) | 2026-11-27 | 1.0957 | 1.0957 | **PASS** | [open](https://data.ecb.europa.eu/data/datasets/EXR/EXR.D.USD.EUR.SP00.A) · [API](https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=jsondata&startPeriod=2026-11-27&endPeriod=2026-11-27) |
| r − g, Italy (pp, derived) | 2026-Q2 | 1.49 | 1.49 | **PASS** | [open](https://ec.europa.eu/eurostat/databrowser/view/namq_10_gdp/default/table) · [API](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/namq_10_gdp/Q.CP_MEUR.SCA.B1GQ.IT?format=SDMX-CSV&startPeriod=2026-Q2&endPeriod=2026-Q2) |

Notes:

- BTP–Bund spread (bp): IT 10Y 4.68% − DE 10Y 3.416% (DE page: https://data.ecb.europa.eu/data/datasets/IRS/IRS.M.DE.L.L40.CI.0000.EUR.N.Z)
- r − g, Italy (pp, derived): r = avg 10Y yield 2026-04, 2026-05, 2026-06 = 3.797%; g = 576,916.0 / 563,892.0 − 1 = 2.310%

## Manual checks (done by hand on the source website)

| Series | Period | Dashboard | Value on source page | Checked by / date |
|---|---|---|---|---|
| Real GDP growth, Italy (% y/y) | 2026-Q3 | 0.8 |  |  |
| HICP inflation, Italy (% y/y) | 2026-10 | 5.6 |  |  |
| Unemployment rate, Italy (%) | 2026-09 | 6.3 |  |  |
| Gov. debt, Italy (% of GDP) | 2026-Q2 | 139.9 |  |  |
| BTP–Bund spread (bp) | 2026-10 | 126.0 |  |  |
| EUR/USD (USD per EUR) | 2026-11-27 | 1.0957 |  |  |
| r − g, Italy (pp, derived) | 2026-Q2 | 1.49 |  |  |
