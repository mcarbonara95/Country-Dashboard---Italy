"""Check one Italy observation per dashboard series against the original source,
using a different API route than the dashboard's fetch (Eurostat SDMX 2.1 CSV, ECB SDMX JSON),
and write VERIFICATION.md with links to the human-readable source pages for a manual check.

Usage:  python scripts/verify_data.py
"""
import csv
import io
import json
import os
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SDMX = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/"
ECBJ = "https://data-api.ecb.europa.eu/service/data/"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "macro-dashboard-verify/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def estat(dataset, key, period):
    url = f"{SDMX}{dataset}/{key}?format=SDMX-CSV&startPeriod={period}&endPeriod={period}"
    rows = list(csv.DictReader(io.StringIO(get(url))))
    return float(rows[0]["OBS_VALUE"]), url


def ecb(flow, key, period):
    url = f"{ECBJ}{flow}/{key}?format=jsondata&startPeriod={period}&endPeriod={period}"
    d = json.loads(get(url))
    obs = next(iter(d["dataSets"][0]["series"].values()))["observations"]
    return float(next(iter(obs.values()))[0]), url


def main():
    with open(os.path.join(ROOT, "data", "data.json"), encoding="utf-8") as f:
        data = json.load(f)
    by = {i["id"]: i for i in data["indicators"]}

    def it_obs(iid, idx=0):
        return by[iid]["series"][idx]["data"][-1]

    checks = []

    def add(name, iid, dash_period, dash_val, src_val, url, page, tol, note=""):
        ok = abs(dash_val - src_val) <= tol
        checks.append((name, dash_period, dash_val, src_val, "PASS" if ok else "FAIL", url, page, note))

    p, v = it_obs("gdp")
    s, u = estat("namq_10_gdp", f"Q.CLV_PCH_SM.SCA.B1GQ.IT", p)
    add("Real GDP growth, Italy (% y/y)", "gdp", p, v, s, u,
        "https://ec.europa.eu/eurostat/databrowser/view/namq_10_gdp/default/table", 0.001)

    p, v = it_obs("hicp")
    s, u = estat("prc_hicp_minr", f"M.RCH_A.TOTAL.IT", p)
    add("HICP inflation, Italy (% y/y)", "hicp", p, v, s, u,
        "https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_minr/default/table", 0.001)

    p, v = it_obs("unemp")
    s, u = estat("une_rt_m", f"M.SA.TOTAL.PC_ACT.T.IT", p)
    add("Unemployment rate, Italy (%)", "unemp", p, v, s, u,
        "https://ec.europa.eu/eurostat/databrowser/view/une_rt_m/default/table", 0.001)

    p, v = it_obs("debt")
    s, u = estat("gov_10q_ggdebt", f"Q.GD.S13.PC_GDP.IT", p)
    add("Gov. debt, Italy (% of GDP)", "debt", p, v, s, u,
        "https://ec.europa.eu/eurostat/databrowser/view/gov_10q_ggdebt/default/table", 0.001)

    p, v = it_obs("spread")
    yi, u1 = ecb("IRS", "M.IT.L.L40.CI.0000.EUR.N.Z", p)
    yd, _ = ecb("IRS", "M.DE.L.L40.CI.0000.EUR.N.Z", p)
    add("BTP–Bund spread (bp)", "spread", p, v, round((yi - yd) * 100), u1,
        "https://data.ecb.europa.eu/data/datasets/IRS/IRS.M.IT.L.L40.CI.0000.EUR.N.Z", 0.5,
        f"IT 10Y {yi}% − DE 10Y {yd}% (DE page: https://data.ecb.europa.eu/data/datasets/IRS/IRS.M.DE.L.L40.CI.0000.EUR.N.Z)")

    p, v = it_obs("fx")
    s, u = ecb("EXR", "D.USD.EUR.SP00.A", p)
    add("EUR/USD (USD per EUR)", "fx", p, v, s, u,
        "https://data.ecb.europa.eu/data/datasets/EXR/EXR.D.USD.EUR.SP00.A", 0.00001)

    # Derived r - g: recompute independently from raw inputs
    p, v = it_obs("rg")
    y, q = p.split("-Q")
    months = [f"{y}-{m:02d}" for m in range((int(q) - 1) * 3 + 1, int(q) * 3 + 1)]
    r = sum(ecb("IRS", "M.IT.L.L40.CI.0000.EUR.N.Z", m)[0] for m in months) / 3
    n1, u = estat("namq_10_gdp", "Q.CP_MEUR.SCA.B1GQ.IT", p)
    n0, _ = estat("namq_10_gdp", "Q.CP_MEUR.SCA.B1GQ.IT", f"{int(y) - 1}-Q{q}")
    g = (n1 / n0 - 1) * 100
    add("r − g, Italy (pp, derived)", "rg", p, v, round(r - g, 2), u,
        "https://ec.europa.eu/eurostat/databrowser/view/namq_10_gdp/default/table", 0.011,
        f"r = avg 10Y yield {', '.join(months)} = {r:.3f}%; g = {n1:,.1f} / {n0:,.1f} − 1 = {g:.3f}%")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Data verification",
        "",
        f"Run: **{now}** · Dashboard data last refreshed: **{data['last_refresh_utc']}**",
        "",
        "Each row takes the latest Italy observation shown on the dashboard and compares it with the value "
        "returned by the original source through a *different* query route than the dashboard uses "
        "(Eurostat SDMX 2.1 CSV instead of JSON-stat; ECB SDMX-JSON instead of CSV). "
        "The \"Source page\" link opens the human-readable table at the source for a manual check.",
        "",
        "| Series | Period | Dashboard | Source | Result | Source page |",
        "|---|---|---|---|---|---|",
    ]
    for name, per, dv, sv, res, url, page, note in checks:
        lines.append(f"| {name} | {per} | {dv} | {sv} | **{res}** | [open]({page}) · [API]({url}) |")
    lines += ["", "Notes:", ""]
    lines += [f"- {c[0]}: {c[7]}" for c in checks if c[7]]
    lines += ["", "## Manual checks (done by hand on the source website)", "",
              "| Series | Period | Dashboard | Value on source page | Checked by / date |", "|---|---|---|---|---|"]
    lines += [f"| {c[0]} | {c[1]} | {c[2]} |  |  |" for c in checks]
    with open(os.path.join(ROOT, "VERIFICATION.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    for c in checks:
        print(f"{c[4]}  {c[0]:38s} {c[1]:10s} dashboard={c[2]}  source={c[3]}")
    if any(c[4] == "FAIL" for c in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
