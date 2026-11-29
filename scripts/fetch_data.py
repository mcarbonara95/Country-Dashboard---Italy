"""Fetch Italy macro indicators from primary sources (Eurostat, ECB) and write data/data.json.

Standard library only, so it runs anywhere (locally or in GitHub Actions) with no installs.
Usage:  python scripts/fetch_data.py
"""
import csv
import io
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FILE = os.path.join(ROOT, "data", "data.json")
LOG_FILE = os.path.join(ROOT, "logs", "refresh_log.csv")

START_Q, START_M, START_D = "2015-Q1", "2015-01", "2015-01-01"
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
ECB = "https://data-api.ecb.europa.eu/service/data/"
EA = "EA21"  # Euro area, fixed 21-country composition (Bulgaria joined 1 Jan 2026), back-calculated


def http_get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "macro-dashboard/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # network hiccup -> retry with backoff
            if i == tries - 1:
                raise
            print(f"  retry {i + 1} for {url}: {e}", file=sys.stderr)
            time.sleep(5 * (i + 1))


def eurostat(dataset, params, since):
    """Return {geo: [[period, value], ...]} from the Eurostat JSON-stat API (all non-geo dims fixed)."""
    q = "&".join(f"{k}={v}" for k, v in params) + f"&sinceTimePeriod={since}"
    url = f"{EUROSTAT}{dataset}?{q}"
    d = json.loads(http_get(url))
    ids, sizes = d["id"], d["size"]
    geo_idx = d["dimension"]["geo"]["category"]["index"]
    time_idx = d["dimension"]["time"]["category"]["index"]
    times = sorted(time_idx, key=time_idx.get)
    # strides for row-major flattening
    strides = [1] * len(sizes)
    for i in range(len(sizes) - 2, -1, -1):
        strides[i] = strides[i + 1] * sizes[i + 1]
    gpos, tpos = ids.index("geo"), ids.index("time")
    out = {}
    for geo, gi in geo_idx.items():
        rows = []
        for t in times:
            flat = gi * strides[gpos] + time_idx[t] * strides[tpos]
            v = d["value"].get(str(flat))
            if v is not None:
                rows.append([t, float(v)])
        out[geo] = rows
    return out, url, d.get("updated")


def ecb(flow, key, since):
    """Return [[period, value], ...] from the ECB Data Portal SDMX API (CSV)."""
    url = f"{ECB}{flow}/{key}?format=csvdata&startPeriod={since}"
    rows = []
    for r in csv.DictReader(io.StringIO(http_get(url))):
        if r.get("OBS_VALUE") not in (None, "", "NaN"):
            rows.append([r["TIME_PERIOD"], float(r["OBS_VALUE"])])
    return rows, url


def diff(a, b, scale=1.0, nd=1):
    """a - b on matching periods, times scale."""
    bm = dict(b)
    return [[t, round((v - bm[t]) * scale, nd)] for t, v in a if t in bm]


def yoy(rows, lag=4):
    m = dict(rows)
    out = []
    for t, v in rows:
        y, q = t.split("-Q")
        prev = f"{int(y) - 1}-Q{q}"
        if prev in m:
            out.append([t, round((v / m[prev] - 1) * 100, 2)])
    return out


def q_avg_of_monthly(rows):
    """Quarterly average of monthly rows; only complete quarters."""
    buckets = {}
    for t, v in rows:
        y, mo = t.split("-")
        buckets.setdefault(f"{y}-Q{(int(mo) - 1) // 3 + 1}", []).append(v)
    return [[q, round(sum(v) / 3, 3)] for q, v in sorted(buckets.items()) if len(v) == 3]


def build():
    ind = []
    errors = []

    def safe(name, fn):
        try:
            print(f"Fetching {name} ...")
            fn()
        except Exception as e:
            errors.append(f"{name}: {e}")
            print(f"  FAILED {name}: {e}", file=sys.stderr)

    # 1. Real GDP growth
    def gdp():
        qq, u1, upd = eurostat("namq_10_gdp", [("geo", "IT"), ("geo", EA), ("unit", "CLV_PCH_PRE"),
                                                ("s_adj", "SCA"), ("na_item", "B1GQ")], START_Q)
        yy, u2, _ = eurostat("namq_10_gdp", [("geo", "IT"), ("geo", EA), ("unit", "CLV_PCH_SM"),
                                              ("s_adj", "SCA"), ("na_item", "B1GQ")], START_Q)
        ind.append({
            "id": "gdp", "title": "Real GDP growth",
            "units": "% change, year over year (chain-linked volumes, seasonally & calendar adjusted)",
            "frequency": "Quarterly", "chart": "line",
            "source": "Eurostat, namq_10_gdp (national accounts compiled by ISTAT)",
            "source_urls": [u2, u1], "source_updated": upd,
            "transform": "Published by Eurostat as % change vs. same quarter of previous year (CLV_PCH_SM). "
                         "Quarter-on-quarter % change (CLV_PCH_PRE) shown in the latest-value line.",
            "series": [{"name": "Italy", "entity": "IT", "data": yy["IT"]},
                       {"name": "Euro area (21)", "entity": "EA", "data": yy[EA]}],
            "extra": {"Italy q/q %": qq["IT"][-1] if qq["IT"] else None,
                      "Euro area q/q %": qq[EA][-1] if qq[EA] else None},
        })

    # 2. HICP inflation
    def hicp():
        s, u, upd = eurostat("prc_hicp_minr", [("geo", "IT"), ("geo", EA), ("unit", "RCH_A"),
                                               ("coicop18", "TOTAL")], START_M)
        ind.append({
            "id": "hicp", "title": "HICP inflation",
            "units": "% change, year over year (all-items HICP)",
            "frequency": "Monthly", "chart": "line", "ref_line": {"value": 2, "label": "ECB 2% target"},
            "source": "Eurostat, prc_hicp_minr (HICP, ECOICOP ver. 2; Italian data compiled by ISTAT)",
            "source_urls": [u], "source_updated": upd,
            "transform": "None. Annual rate of change (RCH_A) as published. Note: Eurostat moved HICP to the "
                         "ECOICOP ver. 2 classification in Feb 2026; the older prc_hicp_manr table is discontinued.",
            "series": [{"name": "Italy", "entity": "IT", "data": s["IT"]},
                       {"name": "Euro area (21)", "entity": "EA", "data": s[EA]}],
        })

    # 3. Unemployment
    def unemp():
        s, u, upd = eurostat("une_rt_m", [("geo", "IT"), ("geo", EA), ("s_adj", "SA"), ("age", "TOTAL"),
                                          ("sex", "T"), ("unit", "PC_ACT")], START_M)
        ind.append({
            "id": "unemp", "title": "Unemployment rate",
            "units": "% of labour force, ages 15–74, seasonally adjusted",
            "frequency": "Monthly", "chart": "line",
            "source": "Eurostat, une_rt_m (Labour Force Survey; Italian data compiled by ISTAT)",
            "source_urls": [u], "source_updated": upd,
            "transform": "None. Level as published.",
            "series": [{"name": "Italy", "entity": "IT", "data": s["IT"]},
                       {"name": "Euro area (21)", "entity": "EA", "data": s[EA]}],
        })

    # 4. Government debt
    def debt():
        s, u, upd = eurostat("gov_10q_ggdebt", [("geo", "IT"), ("geo", EA), ("unit", "PC_GDP"),
                                                ("sector", "S13"), ("na_item", "GD")], START_Q)
        ind.append({
            "id": "debt", "title": "General government gross debt",
            "units": "% of GDP (Maastricht debt, consolidated, nominal value)",
            "frequency": "Quarterly", "chart": "line", "ref_line": {"value": 60, "label": "EU 60% reference"},
            "source": "Eurostat, gov_10q_ggdebt (government finance statistics; reported by ISTAT / Banca d'Italia)",
            "source_urls": [u], "source_updated": upd,
            "transform": "None. Ratio as published (debt over the sum of the last four quarters of nominal GDP).",
            "series": [{"name": "Italy", "entity": "IT", "data": s["IT"]},
                       {"name": "Euro area (21)", "entity": "EA", "data": s[EA]}],
        })

    yields = {}

    # 5. Sovereign spreads vs Germany
    def spread():
        urls = []
        for c in ["IT", "DE", "FR", "ES", "U2"]:
            yields[c], u = ecb("IRS", f"M.{c}.L.L40.CI.0000.EUR.N.Z", START_M)
            urls.append(u)
        ind.append({
            "id": "spread", "title": "10-year sovereign spread vs. Germany",
            "units": "Basis points (10Y government bond yield minus German 10Y yield)",
            "frequency": "Monthly (monthly average yields)", "chart": "line", "ref_line": {"value": 0, "label": ""},
            "source": "ECB Data Portal, IRS dataset (long-term interest rates for convergence purposes)",
            "source_urls": urls,
            "transform": "Spread = (country 10Y yield − Germany 10Y yield) × 100. "
                         "Italy's latest 10Y (BTP) and German 10Y (Bund) yield levels shown below the chart.",
            "series": [{"name": "Italy − Germany", "entity": "IT", "data": diff(yields["IT"], yields["DE"], 100, 0)},
                       {"name": "France − Germany", "entity": "FR", "data": diff(yields["FR"], yields["DE"], 100, 0)},
                       {"name": "Spain − Germany", "entity": "ES", "data": diff(yields["ES"], yields["DE"], 100, 0)}],
            "extra": {"Italy 10Y yield %": yields["IT"][-1], "Germany 10Y yield %": yields["DE"][-1]},
        })

    # 6. EUR/USD
    def fx():
        s, u = ecb("EXR", "D.USD.EUR.SP00.A", START_D)
        ind.append({
            "id": "fx", "title": "EUR/USD exchange rate",
            "units": "US dollars per 1 euro (USD/EUR). Higher = stronger euro",
            "frequency": "Daily (business days)", "chart": "line",
            "source": "ECB Data Portal, EXR dataset (euro foreign exchange reference rate, 14:15 CET)",
            "source_urls": [u],
            "transform": "None. Quotation convention: direct quote for a US resident / indirect for a euro-area "
                         "resident — amount of USD per one EUR. Italy uses the euro, so this is the common euro-area rate.",
            "series": [{"name": "USD per EUR", "entity": "IT", "data": s}],
        })

    # 7. Debt-sustainability lens: interest-growth differential (derived)
    def r_g():
        ngdp, u, upd = eurostat("namq_10_gdp", [("geo", "IT"), ("geo", EA), ("unit", "CP_MEUR"),
                                                ("s_adj", "SCA"), ("na_item", "B1GQ")], "2014-Q1")
        g_it, g_ea = yoy(ngdp["IT"]), yoy(ngdp[EA])
        r_it, r_ea = q_avg_of_monthly(yields["IT"]), q_avg_of_monthly(yields["U2"])
        ind.append({
            "id": "rg", "title": "Interest-growth differential (r − g)",
            "units": "Percentage points: 10Y government bond yield minus nominal GDP growth (y/y)",
            "frequency": "Quarterly", "chart": "line", "ref_line": {"value": 0, "label": "r = g"},
            "derived": True,
            "source": "Derived: ECB Data Portal IRS (10Y yields) and Eurostat namq_10_gdp (nominal GDP, current prices, SCA)",
            "source_urls": [u], "source_updated": upd,
            "transform": "r = quarterly average of monthly 10Y yields (Italy; euro-area GDP-weighted 10Y for EA). "
                         "g = % change in nominal GDP vs. same quarter a year earlier (computed from CP_MEUR levels). "
                         "Above zero, debt/GDP rises unless the government runs a big enough primary surplus. "
                         "Uses the market yield (marginal cost), not the average cost of the existing debt stock.",
            "series": [{"name": "Italy", "entity": "IT", "data": diff(r_it, g_it, 1, 2)},
                       {"name": "Euro area", "entity": "EA", "data": diff(r_ea, g_ea, 1, 2)}],
        })

    for name, fn in [("gdp", gdp), ("hicp", hicp), ("unemp", unemp), ("debt", debt),
                     ("spread", spread), ("fx", fx), ("rg", r_g)]:
        safe(name, fn)

    order = ["gdp", "hicp", "unemp", "debt", "rg", "spread", "fx"]
    ind.sort(key=lambda x: order.index(x["id"]))
    for i in ind:
        i["latest_observation"] = max((s["data"][-1][0] for s in i["series"] if s["data"]), default=None)
    return ind, errors


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    indicators, errors = build()
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

    old = {}
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            old = json.load(f)
    # Keep the last good copy of any series that failed this run
    if errors and old:
        have = {i["id"] for i in indicators}
        indicators += [i for i in old.get("indicators", []) if i["id"] not in have]

    status = "success" if not errors else ("partial" if indicators else "failed")
    if status != "failed":
        out = {
            "country": "Italy",
            "question": "Can Italy sustain its public debt, and how does its economy compare with the euro area?",
            "last_refresh_utc": now,
            "last_refresh_status": status,
            "errors": errors,
            "indicators": indicators,
        }
        os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, separators=(",", ":"))

    new_log = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_log:
            w.writerow(["refresh_utc", "status", "latest_observations", "errors"])
        w.writerow([now, status, "; ".join(f"{i['id']}={i['latest_observation']}" for i in indicators),
                    " | ".join(errors)])
    print(f"{status.upper()} at {now}")
    for i in indicators:
        print(f"  {i['id']:7s} latest {i['latest_observation']}")
    sys.exit(1 if status == "failed" else 0)


if __name__ == "__main__":
    main()
