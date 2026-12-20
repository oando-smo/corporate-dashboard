"""Build the data files for the Corporate Development Statistics site.

This is a Python copy of the Power Query sources and of the DAX measures [App Data - Series] and
[App Data - Events] in the CORPORATE Power BI model, so the site draws the same pages without Power BI.
Nothing is read from the corporate Excel workbook any more.

Output:
  data/series.txt  same text as [App Data - Series]: blocks "key:yyyy-mm-dd,value;..." joined by "~"
  data/events.txt  same text as [App Data - Events] (unescaped): fields split by U+00A6, rows by U+00B6
  data/meta.json   time of the build and the result of every source

Sources (every one is fetched on its own; a source that fails keeps the rows saved from earlier runs):
  brent      Yahoo Finance chart API, BZ=F daily close
  gprod      EIA Short-Term Energy Outlook STEO_m.xlsx, sheet 3atab, world production (historical months only);
             when eia.gov refuses the download, the EIA API (needs the free key in the repository secret EIA_KEY)
  gcons      same, world consumption
  ngx        NGX doclib API, NGXOILGAS index daily close
  nig        CBN GetAllCrudeOilPrices, domProd (mb/d)
  res        CBN GetAllReserves, last reading of each month ($ bn)
  inf        CBN GetAllInflationRates, headline year on year (%)
  fx         CBN GetAllNFEM_Rates weighted average from 2 Dec 2024, GetAllExchangeRates USD selling before that
  unemp      World Bank SL.UEM.TOTL.ZS (annual %)
  gdpg       NBS GDP report workbook (microdata catalog 147), real GDP growth, added to the history in data/seed
  gdpc       NBS nominal GDP at market prices, World Bank population, CBN official rate; TTM GDP per capita in USD
  theft      NUPRC's full year crude oil theft or losses figure, read from Nairametrics and BusinessDay headlines that
             report it (WordPress API search), added to the history in data/seed; NUPRC's own site has no data feed
  powG       NERC Operational Performance Factsheets, average hourly generation (MW), added to the history in data/seed
  faac       Federal Ministry of Information FAAC releases (WordPress API), total shared (N bn)
  faacG      same releases, gross revenue (N bn)
  events     data/events/archive.json plus the live news feeds the model reads, with the model's tagging rules
             (Rigzone and World Oil added 20 Dec 2026 because eia.gov refuses GitHub);
             new events are added to the archive so nothing ages out.
"""
import html, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, zipfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(ROOT, "data", *p)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
# eia.gov refuses requests that claim to be a web browser from a cloud machine, but serves the same files to a client that
# names itself, as Power BI does. So eia.gov is asked with this honest name (20 Dec 2026).
SITE_UA = "OandoSMO-CorporateDashboard/1.0 (+https://oando-smo.github.io/corporate-dashboard/)"
LAGOS = timezone(timedelta(hours=1))
TODAY = datetime.now(LAGOS).date()
STATUS = {}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MON3 = [m[:3] for m in MONTHS]
ORDER = ["brent", "gprod", "gcons", "ngx", "nig", "res", "inf", "gdpg", "gdpc", "fx", "unemp", "theft", "powG", "faac", "faacG"]
FMT = {"brent": 2, "gprod": 4, "gcons": 4, "ngx": 2, "nig": 4, "res": 4, "inf": 4, "gdpg": 4, "gdpc": 2, "fx": 2,
       "unemp": 4, "theft": 4, "powG": 2, "faac": 3, "faacG": 3}


# ---------------------------------------------------------------- helpers
def get(url, tries=3, accept="*/*", timeout=60, binary=False):
    last = None
    for i in range(tries):
        ua = SITE_UA if "eia.gov/" in url else UA
        req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": accept})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
                return b if binary else b.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:
            last = type(e).__name__ + ": " + str(e)[:80]
        time.sleep(2 + 4 * i)
    raise RuntimeError(last)


def jget(url, **kw):
    return json.loads(get(url, accept="application/json", **kw))


def fmt(x, nd):
    """DAX FORMAT(x, "0.##..."): half away from zero, trailing zeros dropped, a whole number keeps its point ("4047.")."""
    q = Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)
    s = format(q, "f")
    if "." in s:
        s = s.rstrip("0")
    if s in ("-0.", "-0"):
        s = "0."
    return s


def round_even(x, nd):
    return round(float(x), nd)  # Power Query Number.Round rounds half to even, as Python does


def num(v):
    if v is None or v == "":
        return None
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, obj, compact=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        if compact:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def write_if_changed(path, text):
    old = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = f.read()
    if old != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return True
    return False


def dedup_sorted(pairs):
    """pairs of (iso date, value) in feed order; the first value for a date wins, as in the model; sorted ascending."""
    m = {}
    for d, v in pairs:
        if d and v is not None and d not in m:
            m[d] = v
    return sorted(m.items())


# ---------------------------------------------------------------- live series (replace the cache when the source answers)
def s_brent():
    j = jget("https://query1.finance.yahoo.com/v8/finance/chart/BZ=F?period1=1388534400&period2=9999999999&interval=1d")
    res = j["chart"]["result"][0]
    off = res["meta"].get("gmtoffset") or 0
    q = res["indicators"]["quote"][0]
    out = []
    for t, c in zip(res["timestamp"], q["close"]):
        if c is None:
            continue
        d = (datetime(1970, 1, 1) + timedelta(seconds=t + off)).date().isoformat()
        out.append((d, round_even(c, 2)))
    return dedup_sorted(out)


_STEO = {}


def steo():
    if "rows" in _STEO:
        return _STEO["rows"]
    import openpyxl
    b = get("https://www.eia.gov/outlooks/steo/xls/STEO_m.xlsx", binary=True, timeout=120)
    wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)
    ds = list(wb["Dates"].iter_rows(min_row=1, max_row=8, values_only=True))
    begin, last = int(ds[4][3]), int(ds[6][3])
    tab = list(wb["3atab"].iter_rows(min_row=1, max_row=20, values_only=True))
    prod, cons = tab[5], tab[18]
    by, bm = begin // 100, begin % 100
    rows = []
    for n in range(0, len(prod) - 2):
        y, m = by + (bm - 1 + n) // 12, (bm - 1 + n) % 12 + 1
        if y * 100 + m > last:
            break
        p, c = num(prod[n + 2]) if n + 2 < len(prod) else None, num(cons[n + 2]) if n + 2 < len(cons) else None
        if p is None:
            continue
        rows.append(("%04d-%02d-01" % (y, m), p, c))
    _STEO["rows"] = rows
    return rows


def steo_api():
    """EIA's own API for the same STEO series (PAPR_WORLD, PATC_WORLD). eia.gov refuses downloads from cloud machines,
    so the workbook cannot be read on GitHub; the API can, with a free key saved as the repository secret EIA_KEY.
    The API also holds STEO's forecast months, so only months up to the last historical month are kept: the month
    before the current one once the month's STEO is out (it is always released before the 15th), else two months back."""
    key = os.environ.get("EIA_KEY", "").strip()
    if not key:
        raise RuntimeError("workbook refused and no EIA_KEY secret for the EIA API")
    if "api" in _STEO:
        return _STEO["api"]
    u = ("https://api.eia.gov/v2/steo/data/?api_key=" + urllib.parse.quote(key) +
         "&frequency=monthly&data%5B0%5D=value&facets%5BseriesId%5D%5B%5D=PAPR_WORLD&facets%5BseriesId%5D%5B%5D=PATC_WORLD"
         "&start=2022-01&sort%5B0%5D%5Bcolumn%5D=period&sort%5B0%5D%5Bdirection%5D=asc&length=5000")
    data = jget(u)["response"]["data"]
    first = TODAY.replace(day=1)
    last = (first - timedelta(days=1)).replace(day=1)
    if TODAY.day < 15:
        last = (last - timedelta(days=1)).replace(day=1)
    prod, cons = {}, {}
    for r in data:
        d = r["period"] + "-01"
        if d > last.isoformat():
            continue
        (prod if r["seriesId"] == "PAPR_WORLD" else cons)[d] = num(r["value"])
    _STEO["api"] = [(d, prod[d], cons.get(d)) for d in sorted(prod) if prod[d] is not None]
    return _STEO["api"]


def steo_rows():
    try:
        return steo()
    except Exception as e:
        try:
            return steo_api()
        except Exception as e2:
            raise RuntimeError("STEO workbook: %s; EIA API: %s" % (str(e)[:40], str(e2)[:80]))


def s_gprod():
    return [(d, p) for d, p, c in steo_rows()]


def s_gcons():
    return [(d, c) for d, p, c in steo_rows() if c is not None]


def s_ngx():
    j = jget("https://doclib.ngxgroup.com/REST/api/chartdata/NGXOILGAS?path=IndiciesData")
    out = []
    for e, v in j["IndiciesData"]:
        if e is None or v is None:
            continue
        out.append(((datetime(1970, 1, 1) + timedelta(milliseconds=e)).date().isoformat(), float(v)))
    return dedup_sorted(out)


def s_nig():
    out = []
    for r in jget("https://www.cbn.gov.ng/api/GetAllCrudeOilPrices"):
        try:
            d = date(int(r["tyear"]), int(r["tmonth"]), 1).isoformat()
        except Exception:
            continue
        out.append((d, num(r.get("domProd"))))
    return dedup_sorted(out)


def s_res():
    by_month = {}
    for r in jget("https://www.cbn.gov.ng/api/GetAllReserves", timeout=120):
        md, g = str(r.get("moveDate") or ""), num(r.get("gross"))
        try:
            d = date(int(md[6:10]), int(md[3:5]), int(md[0:2]))
        except Exception:
            continue
        if g is None:
            continue
        k = (d.year, d.month)
        if k not in by_month or d > by_month[k][0]:
            by_month[k] = (d, g / 1e9)
    return sorted((d.isoformat(), v) for d, v in by_month.values())


def s_inf():
    out = []
    for r in jget("https://www.cbn.gov.ng/api/GetAllInflationRates"):
        try:
            d = date(int(r["tyear"]), int(r["tmonth"]), 1).isoformat()
        except Exception:
            continue
        out.append((d, num(r.get("allItemsYearOn"))))
    return dedup_sorted(out)


def s_fx():
    start, nfem_from = date(2023, 1, 1), date(2024, 12, 2)
    rows = {}
    for r in jget("https://www.cbn.gov.ng/api/GetAllExchangeRates?format=json", timeout=180):
        if str(r.get("currency") or "").strip().upper() != "US DOLLAR":
            continue
        try:
            d = date.fromisoformat(str(r.get("ratedate"))[:10])
        except Exception:
            continue
        v = num(r.get("sellingrate"))
        if v is not None and start <= d < nfem_from and d not in rows:
            rows[d] = v
    for r in jget("https://www.cbn.gov.ng/api/GetAllNFEM_Rates"):
        p = str(r.get("ratedate") or "").split("-")
        try:
            d = date(int(p[2]), MONTHS.index(p[0]) + 1, int(p[1]))
        except Exception:
            continue
        v = num(r.get("weightedAvgRate"))
        if v is not None and d >= start and d not in rows:
            rows[d] = v
    return sorted((d.isoformat(), v) for d, v in rows.items())


def s_unemp():
    j = jget("https://api.worldbank.org/v2/country/NGA/indicator/SL.UEM.TOTL.ZS?format=json&per_page=200")
    out = []
    for r in j[1] or []:
        v = r.get("value")
        if v is None:
            continue
        out.append(("%s-01-01" % r["date"], float(v)))
    return dedup_sorted(out)


LIVE = {"brent": s_brent, "gprod": s_gprod, "gcons": s_gcons, "ngx": s_ngx, "nig": s_nig, "res": s_res,
        "inf": s_inf, "fx": s_fx, "unemp": s_unemp}


def live_series(key):
    path = D("cache", key + ".json")
    cache = load(path, {"rows": []})["rows"]
    try:
        rows = LIVE[key]()
        rows = [(d, fmt(v, FMT[key])) for d, v in rows]
        if len(rows) < 0.9 * len(cache) or (cache and rows and rows[-1][0] < cache[-1][0]):
            STATUS[key] = "kept saved rows (source returned %d rows, last %s)" % (len(rows), rows[-1][0] if rows else "none")
            return cache
        save(path, {"series": key, "rows": [list(r) for r in rows]})
        STATUS[key] = "ok, %d rows to %s" % (len(rows), rows[-1][0])
        return [list(r) for r in rows]
    except Exception as e:
        STATUS[key] = "failed (%s), kept saved rows" % str(e)[:120]
        return cache


# ---------------------------------------------------------------- series kept in data/seed, extended from the web
def seed(key):
    return load(D("seed", key + ".json"))


def add_rows(key, new_rows, note):
    """Add (date, value) rows for dates the seed does not hold yet. Existing rows are never changed."""
    s = seed(key)
    have = {r[0] for r in s["rows"]}
    added = [(d, v) for d, v in new_rows if d not in have and v is not None]
    if added:
        s["rows"] = sorted(s["rows"] + [[d, fmt(v, FMT[key])] for d, v in added])
        save(D("seed", key + ".json"), s, compact=False)
    STATUS[key] = "ok, %s%s" % (note, ", added " + ", ".join(d for d, v in added) if added else ", nothing new")
    return s["rows"]


QEND = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}


def nbs_workbook():
    """The newest NBS GDP report workbook in microdata catalog 147 (zip holding Qn_YYYY_GDP.xlsx)."""
    page = get("https://microdata.nigerianstat.gov.ng/index.php/catalog/147/related-materials", tries=4)
    found = []
    for m in re.finditer(r'href="(https://microdata\.nigerianstat\.gov\.ng/index\.php/catalog/147/download/(\d+))"[^>]*>([^<]*)', page):
        found.append((int(m.group(2)), m.group(1), m.group(3)))
    best = None
    for did, url, title in sorted(found, reverse=True):
        try:
            b = get(url, binary=True, tries=4, timeout=120)
        except Exception:
            continue
        if b[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(b))
            names = [n for n in z.namelist() if n.lower().endswith(".xlsx")]
            if names:
                best = (url, z.read(names[0]))
                break
            if any(n.endswith("[Content_Types].xml") for n in z.namelist()):
                best = (url, b)
                break
    if not best:
        raise RuntimeError("no GDP workbook found in catalog 147")
    import openpyxl
    return best[0], openpyxl.load_workbook(io.BytesIO(best[1]), read_only=True, data_only=True)


def nbs_row(wb, sheet_word, label_test):
    """Read one labelled row of an NBS sheet as {quarter end date: value}."""
    ws = next(wb[n] for n in wb.sheetnames if sheet_word in n.lower())
    rows = list(ws.iter_rows(values_only=True))
    qi = next(i for i, r in enumerate(rows) if sum(1 for c in r if str(c).strip() in ("Q1", "Q2", "Q3", "Q4")) >= 3)
    years, y = [], None
    for c in rows[qi - 1]:
        if isinstance(c, (int, float)) and 1990 < c < 2100:
            y = int(c)
        years.append(y)
    target = next(r for r in rows if r and r[0] and label_test(str(r[0]).strip().lower()))
    out = {}
    for j, q in enumerate(rows[qi]):
        q = str(q).strip()
        if q in ("Q1", "Q2", "Q3", "Q4") and j < len(target) and years[j] and num(target[j]) is not None:
            out["%d-%s" % (years[j], QEND[int(q[1])])] = num(target[j])
    return out


_NBS = {}


def nbs():
    if not _NBS:
        url, wb = nbs_workbook()
        _NBS["url"] = url
        _NBS["growth"] = nbs_row(wb, "real gdp growth", lambda s: "2019 constant" in s)
        _NBS["nominal"] = nbs_row(wb, "curr", lambda s: "current market" in s.replace("  ", " "))
    return _NBS


def s_gdpg():
    try:
        g = nbs()["growth"]
        return add_rows("gdpg", sorted(g.items()), "NBS workbook " + nbs()["url"].rsplit("/", 1)[-1])
    except Exception as e:
        STATUS["gdpg"] = "failed (%s), kept saved rows" % str(e)[:120]
        return seed("gdpg")["rows"]


def quarter_rate(fx_rows, qend):
    y, m = int(qend[:4]), int(qend[5:7])
    lo = "%04d-%02d-01" % (y, m - 2)
    vals = [float(v) for d, v in fx_rows if lo <= d <= qend]
    return round(sum(vals) / len(vals), 2) if vals else None


def s_gdpc(fx_rows):
    s = seed("gdpc")
    note = ""
    try:
        nominal = nbs()["nominal"]
        have = {r["d"] for r in s["rows"]}
        new = [(d, v) for d, v in sorted(nominal.items()) if d not in have and d > max(have)]
        if new:
            pop = jget("https://api.worldbank.org/v2/country/NGA/indicator/SP.POP.TOTL?format=json&per_page=100")[1]
            pops = {int(r["date"]): int(r["value"]) for r in pop if r.get("value")}
            for d, v in new:
                yr = int(d[:4])
                p = pops.get(yr) or pops[max(pops)]
                rate = quarter_rate(fx_rows, d)
                if rate is None:
                    break
                s["rows"].append({"d": d, "gdp_bn": round(v / 1000, 2), "pop": p, "rate": rate})
                note += ", added " + d
            save(D("seed", "gdpc.json"), s, compact=False)
        STATUS["gdpc"] = "ok" + (note or ", nothing new")
    except Exception as e:
        STATUS["gdpc"] = "failed (%s), kept saved rows" % str(e)[:120]
    rows = s["rows"]
    out = []
    for i in range(3, len(rows)):
        w = rows[i - 3:i + 1]
        ttm_n = sum(r["gdp_bn"] for r in w) * 1e9 / rows[i]["pop"]
        out.append([rows[i]["d"], fmt(ttm_n / (sum(r["rate"] for r in w) / 4), 2)])
    return out


def s_powg():
    try:
        page = get("https://nerc.gov.ng/resource-category/operational-performance-factsheet/")
        last = max(r[0] for r in seed("powG")["rows"])
        found = []
        for slug in sorted(set(re.findall(r"https://nerc\.gov\.ng/resources/operational-performance-factsheet-([a-z]+)-(\d{4})/", page))):
            mon, yr = slug
            if mon.capitalize() not in MONTHS:
                continue
            d = "%s-%02d-01" % (yr, MONTHS.index(mon.capitalize()) + 1)
            if d <= last:
                continue
            t = get("https://nerc.gov.ng/resources/operational-performance-factsheet-%s-%s/" % slug)
            t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
            m = re.search(r"(?i)average hourly generation (?:of|was|stood at)\s*([\d,]+(?:\.\d+)?)\s*MW", t)
            if m:
                found.append((d, num(m.group(1))))
        return add_rows("powG", found, "NERC factsheets")
    except Exception as e:
        STATUS["powG"] = "failed (%s), kept saved rows" % str(e)[:120]
        return seed("powG")["rows"]


def s_theft():
    """NUPRC publishes one full year figure for crude oil theft and losses (million barrels), in its annual report and
    press releases, but its website has no data feed. Nairametrics and BusinessDay report it in their headlines, e.g.
    "Nigeria records 3.33 million barrels of crude oil theft in 2025 - NUPRC". Only a headline that names NUPRC, gives a
    figure in million barrels and names one finished year is used; part year figures (months, quarters, half year,
    year to date) are skipped. A year already held is never changed."""
    q = "search={}&search_columns=post_title&per_page=100&orderby=date&order=desc&_fields=date,link,title"
    found = {}
    try:
        for host in ("https://nairametrics.com", "https://businessday.ng"):
            for term in ("crude%20oil%20theft", "crude%20oil%20losses", "oil%20theft%20NUPRC"):
                try:
                    posts = jget(host + "/wp-json/wp/v2/posts?" + q.format(term), timeout=45, tries=2)
                except Exception:
                    continue
                for p in posts:
                    h = tidy((p.get("title") or {}).get("rendered"), ENTS) or ""
                    hl = h.lower()
                    if "nuprc" not in hl:
                        continue
                    if re.search(r"(?i)\b(%s|quarter|q[1-4]|half|h1|h2|year.to.date|ytd|months?|daily|per day|bpd|b/d)\b" % "|".join(MONTHS), h):
                        continue
                    m = re.search(r"(?i)(\d+(?:\.\d+)?)\s*(?:million|m)\s+barrels\b.*?\b(?:theft|losses|lost|stolen)\b.*?\bin\s+(20\d\d)\b", h) or \
                        re.search(r"(?i)\b(?:theft|losses|lost|stolen)\b.*?(\d+(?:\.\d+)?)\s*(?:million|m)\s+barrels\b.*?\bin\s+(20\d\d)\b", h)
                    if not m:
                        continue
                    yr = int(m.group(2))
                    pub = p.get("date", "")[:4]
                    if yr >= TODAY.year or (pub and int(pub) <= yr):
                        continue  # the year must be over before the figure is published
                    found.setdefault(yr, (num(m.group(1)), p.get("link")))
        rows = [("%d-12-31" % y, v) for y, (v, link) in sorted(found.items()) if v is not None]
        return add_rows("theft", rows, "NUPRC annual figure via press headlines")
    except Exception as e:
        STATUS["theft"] = "failed (%s), kept saved rows" % str(e)[:120]
        return seed("theft")["rows"]


AMT = r"(?:N|\u20a6|NGN)\s?([\d,]+(?:\.\d+)?)\s*(trillion|billion|tn|bn)"


def to_bn(n, unit):
    v = num(n)
    return None if v is None else (v * 1000 if unit.lower() in ("trillion", "tn") else v)


def s_faac():
    """FAAC monthly communiques from the Federal Ministry of Information. Adds months after the last one held."""
    try:
        posts = jget("https://fmino.gov.ng/wp-json/wp/v2/posts?search=FAAC&per_page=100&_fields=date,link,title,content")
        last = max(r[0] for r in seed("faac")["rows"])
        shared, gross = [], []
        for p in posts:
            title = html.unescape(p["title"]["rendered"]).replace("\u00e2\u201a\u00a6", "\u20a6")
            tl = title.lower()
            if "share" not in tl or not any(w in tl for w in ("faac", "lgc", "local govern", "states")):
                continue
            body = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p["content"]["rendered"])))
            amts = re.findall(AMT, title, re.I)
            if not amts:
                continue
            pd = date.fromisoformat(p["date"][:10])
            m = re.search(r"(?i)\b(?:for|of)\s+(?:the month of\s+)?(%s)\b(?:,?\s*(\d{4}))?" % "|".join(MONTHS), title + " " + body[:600])
            if not m:
                m = re.search(r"(?i)\b(%s)\s+(\d{4})\s+revenue" % "|".join(MONTHS), title + " " + body[:600])
            if m:
                mon = MONTHS.index(m.group(1).capitalize()) + 1
                yr = int(m.group(2)) if m.group(2) else (pd.year if mon <= pd.month else pd.year - 1)
            else:
                prev = pd.replace(day=1) - timedelta(days=1)
                mon, yr = prev.month, prev.year
            d = "%04d-%02d-01" % (yr, mon)
            if d <= last:
                continue
            # prefer the exact figure in the text when the title rounds it
            s_val = to_bn(*amts[0])
            mb = re.search(r"(?i)(?:shared|total (?:sum )?of)\s*(?:a total of\s*)?" + AMT, body)
            if mb and abs(to_bn(mb.group(1), mb.group(2)) - s_val) < 0.01 * s_val:
                s_val = to_bn(mb.group(1), mb.group(2))
            shared.append((d, s_val))
            if len(amts) > 1 and ("gross" in tl or " from " in tl):
                gross.append((d, to_bn(*amts[1])))
        a = add_rows("faac", shared, "FMINO FAAC releases")
        b = add_rows("faacG", gross, "FMINO FAAC releases")
        return a, b
    except Exception as e:
        STATUS["faac"] = STATUS["faacG"] = "failed (%s), kept saved rows" % str(e)[:120]
        return seed("faac")["rows"], seed("faacG")["rows"]


# ---------------------------------------------------------------- events (port of the Market Events partitions)
ENTS = [("<![CDATA[", ""), ("]]>", ""), ("&amp;", "&"), ("&#038;", "&"), ("&#39;", "'"), ("&#039;", "'"), ("&apos;", "'"),
        ("&#8217;", "'"), ("&#8216;", "'"), ("&rsquo;", "'"), ("&lsquo;", "'"), ("&quot;", '"'), ("&#8220;", '"'), ("&#8221;", '"'),
        ("&#8211;", "-"), ("&#8212;", "-"), ("&ndash;", "-"), ("&mdash;", "-"), ("&nbsp;", " "), ("&#160;", " "),
        ("\u00a0", " "), ("\u202f", " "), ("&#8230;", "..."), ("&hellip;", "...")]
ENTS_GLOBAL = [("<![CDATA[", ""), ("]]>", ""), ("&amp;", "&"), ("&#39;", "'"), ("&quot;", '"')]


def tidy(t, ents):
    if t is None:
        return None
    for a, b in ents:
        t = t.replace(a, b)
    return t.strip()


def between(s, a, b):
    i = s.find(a)
    if i < 0:
        return ""
    i += len(a)
    j = s.find(b, i)
    return s[i:] if j < 0 else s[i:j]


def has_any(h, words):
    return any(w in h for w in words)


TAGMAP_G = [("Brent", ["brent", "oil price", "crude price", "crude oil", "opec", "oil market", "crude", "barrel", "wti"], []),
            ("GlobalProduction", ["production", "output", "supply", "rig count", "drilling", "refinery", "refining"], ["oil", "crude", "petroleum", "opec", "barrel"]),
            ("GlobalConsumption", ["demand", "consumption"], ["oil", "crude", "petroleum", "fuel", "gasoline", "diesel"]),
            ("FX", ["exchange rate", "naira", "foreign exchange", "forex", "nfem", "devaluation"], []),
            ("Inflation", ["inflation", "consumer price", "cpi"], []),
            ("Reserves", ["external reserve", "foreign reserve", "gross reserve"], []),
            ("Subsidy", ["subsidy", "petrol price", "fuel price", "pms price"], []),
            ("OilTheft", ["oil theft", "crude theft", "pipeline vandal", "illegal refin"], []),
            ("GDP", ["gdp", "gross domestic", "economic growth", "recession"], []),
            ("Unemployment", ["unemployment", "jobless", "labour force", "labor force"], []),
            ("Power", ["electricity", "power sector", "power grid", "national grid", "megawatt", "discos", "gencos", "transmission company"], []),
            ("NGX", ["ngx", "nigerian exchange group", "all-share", "stock market", "equities"], [])]
GLOBAL_TAGS = ["Brent", "GlobalProduction", "GlobalConsumption"]
NIGERIA_TAGS = ["Brent", "FX", "Inflation", "Reserves", "Subsidy", "OilTheft", "GDP", "Unemployment", "Power", "NGX"]
STOP_G = ["seminar", "workshop", "help desk", "vacancy", "vacancies", "recruitment", "tender", "invitation", "expression of interest",
          "obituary", "condolence", "congratulat", "anniversary", "essay competition", "quiz", "sensitization", "sensitisation",
          "campaign", "training", "webinar", "conference", "award", "appointment of", "retirement of", "burial", "memorial",
          "sponsorship", "exhibition", "internship", "scholarship", "clean naira", "competition", "courtesy visit", "valedictory",
          "commissioning of", "donation", "corporate social", "procurement", "prequalification", "staff", "job ",
          "expectations survey", "survey report", "guidance on", "guidelines", "circular", "exposure draft", "framework for",
          "edition", "manual", "re:", "participation of", "inspection agent", "pre-shipment", "pre- shipment", "licensed bdc"]
UP_G = ["rise", "rises", "rose", "rising", "increase", "higher", "surge", "jump", "climb", "gains", "gained", "grew", "growth", "record high", "rebound", "boost"]
DOWN_G = ["fall", "falls", "fell", "declin", "drop", "lower", "slump", "plunge", "cut", "shrink", "record low", "weaken"]

UNEMP_NIG = ["nigeria", "nigerian", "nbs", "fg ", "tinubu", "nysc", "3mtt", "neca", "lagos", "abuja"]
UNEMP_FOREIGN = ["south africa", "egypt", "canada", "ghana", "kenya", " ilo", "global ", "europe", "america", "us stocks", "jobless claims",
                 "ecowas", "west africa", "sub-saharan", "china", "india", "uk ", "britain"]
TAGMAP_N = [("Brent", ["brent", "oil price", "crude price", "crude oil", "opec", "oil market", "barrel", "wti"], []),
            ("GlobalProduction", ["production", "output", "supply", "rig count", "drilling", "refinery", "refining"], ["oil", "crude", "petroleum", "opec", "barrel"]),
            ("GlobalConsumption", ["demand", "consumption", "consume", "appetite"], ["oil", "crude", "petroleum", "fuel", "gasoline", "diesel", "jet fuel", "lng", "gas"]),
            ("FX", ["exchange rate", "naira", "foreign exchange", "forex", "nfem", "devaluation"], []),
            ("Inflation", ["inflation", "consumer price", "cpi", "cost of living", "disinflation", "food prices"], []),
            ("Reserves", ["external reserve", "foreign reserve", "gross reserve", "fx reserve", "import cover"], []),
            ("Subsidy", ["subsidy", "petrol price", "fuel price", "pms price", "petrol prices"], []),
            ("OilTheft", ["oil theft", "crude theft", "pipeline vandal", "illegal refin"], []),
            ("GDP", ["gdp", "gross domestic", "economic growth", "recession", "per capita"], []),
            ("Unemployment", ["unemployment", "underemployment", "jobless", "labour force", "labor force", "job losses", "job creation"], UNEMP_NIG),
            ("Power", ["electricity", "power sector", "power grid", "national grid", "megawatt", "discos", "gencos", "transmission company"], []),
            ("NGX", ["ngx", "nigerian exchange", "all-share", "stock market", "equities", "bourse", "market cap", "stock pick", "capital market"], []),
            ("Budget", ["budget", "appropriation act", "appropriation bill", "faac", "federation account", "fiscal deficit", "government revenue",
                        "federal revenue", "public expenditure", "capital expenditure", "recurrent expenditure", "debt service", "borrowing plan",
                        "mtef", "revenue target", "fiscal outlook", "deficit financing", "tax revenue", "oil revenue", "non-oil revenue",
                        "public debt", "derivation fund"], [])]
ALLOWED_N = [t[0] for t in TAGMAP_N]
STOP_N = ["seminar", "workshop", "help desk", "vacancy", "vacancies", "recruitment", "tender", "invitation", "expression of interest",
          "obituary", "condolence", "congratulat", "anniversary", "essay competition", "quiz", "sensitization", "sensitisation",
          "campaign", "training", "webinar", "conference", "award", "appointment of", "retirement of", "burial", "memorial",
          "sponsorship", "exhibition", "internship", "scholarship", "competition", "courtesy visit", "valedictory", "donation",
          "corporate social", "procurement", "prequalification", "bbnaija", "big brother", "horoscope", "fixtures", "premier league",
          "super eagles", "nollywood", "celebrity", "wedding", "funeral", "opinion:", "editorial:", "exposure draft", "guidelines",
          "circular", "proposed amendment", "top ten stockbroker", "year-to-date", "sounds ngx", "gong", "appoints", "acting managing director"]
UP_N = UP_G + ["hits"]
DOWN_N = DOWN_G + ["softens"]
NIG_PROD = ["production", "output", "barrels", "crude", "petroleum", "refinery"]
NIGERIAN_SOURCES = {"Nairametrics", "BusinessDay", "Premium Times", "NGX Group", "National Accord", "Head Topics Nigeria", "Tribune Online",
                    "Vanguard", "Guardian Nigeria", "Daily Trust", "Leadership", "Sahara Reporters", "The Cable", "Punch", "Investors King",
                    "Techpoint Africa", "The Eagle Online", "Channels TV", "ThisDay"}
CURATED_DUP_URLS = {"https://nairametrics.com/2020/03/20/devaluation-is-here-as-cbn-sells-dollars-at-n380-usd/",
                    "https://www.vanguardngr.com/2017/09/nigeria-exits-recession-economy-grows-0-6-q2-data/",
                    "https://nairametrics.com/2017/04/22/cbns-new-fx-window-for-investors-and-exporters-explained/",
                    "https://en.wikipedia.org/wiki/Occupy_Nigeria"}


def tags_for(headline, allowed, tagmap):
    h = headline.lower()
    hit = [t for t, words, ctx in tagmap if t in allowed and has_any(h, words) and (not ctx or has_any(h, ctx))]
    if "nigeria" in h and has_any(h, NIG_PROD):
        hit.append("NigeriaProduction")
    out = []
    for t in hit:
        if t not in out:
            out.append(t)
    return "|" + "|".join(out) + "|" if out else None


def cause_for(headline):
    t = headline.strip()
    if t.endswith("."):
        t = t[:-1]
    c1, c2 = t[:1], t[1:2]
    lead = c1.lower() if (c1 == c1.upper() and c2 == c2.lower() and c2 != c2.upper()) else c1
    return lead + t[1:]


def rss_date(stamp):
    s = stamp.split(", ", 1)[1].strip() if ", " in stamp else ""
    p = [x for x in s.split(" ") if x]
    try:
        return date(int(p[2]), MON3.index(p[1]) + 1, int(p[0]))
    except Exception:
        return None


def make_rows(items, src, allowed, tagmap, stop, cutoff):
    out = []
    for start, head, link in items:
        if start is None or start < cutoff or not head or len(head) <= 12 or not link or has_any(head.lower(), stop):
            continue
        g = tags_for(head, allowed, tagmap)
        if not g:
            continue
        out.append({"s": start.isoformat(), "e": start.isoformat(), "g": g, "c": cause_for(head), "u": link, "src": src, "r": 3})
    return out


def rss_items(text, ents, iso=False):
    items = []
    for c in text.split("<item>")[1:]:
        head = tidy(between(c, "<title>", "</title>"), ents)
        link = tidy(between(c, "<link>", "</link>"), ents)
        if iso:
            st = between(c, "updated>", "</a10:updated>")
            try:
                d = date(int(st[0:4]), int(st[5:7]), int(st[8:10]))
            except Exception:
                d = None
        else:
            d = rss_date(between(c, "<pubDate>", "</pubDate>"))
        items.append((d, head, link))
    return items


def dated_by_link(items):
    out = []
    for d, head, link in items:
        m = re.search(r"/(20\d\d)/(\d\d)/(\d\d)/", link or "")
        if d is None and m:
            try:
                d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                d = None
        out.append((d, head, link))
    return out


def wp_items(url):
    posts = jget(url, timeout=45, tries=2)
    items = []
    for p in posts:
        try:
            d = datetime.fromisoformat(p["date"][:19]).date()
        except Exception:
            d = None
        items.append((d, tidy((p.get("title") or {}).get("rendered"), ENTS), p.get("link")))
    return items


def localise(row):
    g = row["g"]
    if row["src"] in NIGERIAN_SOURCES:
        for t in ("|Brent|", "|GlobalProduction|", "|GlobalConsumption|"):
            g = g.replace(t, "|")
        if g in ("|", ""):
            return None
    if "|Unemployment|" in g:
        c = row["c"].lower()
        if has_any(c, UNEMP_FOREIGN) and not has_any(c, UNEMP_NIG):
            g = g.replace("|Unemployment|", "|")
            if g in ("|", ""):
                return None
    row["g"] = g
    return row


def fetch_events():
    cutoff = TODAY - timedelta(days=365)
    rows, ok, bad = [], [], []

    def run(name, fn):
        try:
            got = fn()
            rows.extend(got)
            ok.append("%s %d" % (name, len(got)))
        except Exception as e:
            bad.append("%s (%s)" % (name, str(e)[:60]))

    # first partition: global feeds
    run("EIA", lambda: make_rows(rss_items(get("https://www.eia.gov/rss/todayinenergy.xml", tries=2, timeout=45), ENTS_GLOBAL),
                                 "EIA Today in Energy", GLOBAL_TAGS, TAGMAP_G, STOP_G, cutoff))
    run("CBN", lambda: make_rows(rss_items(get("https://www.cbn.gov.ng/api/rssfeed/newsfeed", tries=2, timeout=45), ENTS_GLOBAL, iso=True),
                                 "Central Bank of Nigeria", NIGERIA_TAGS, TAGMAP_G, STOP_G, cutoff))
    run("OilPrice", lambda: make_rows(rss_items(get("https://oilprice.com/rss/main", tries=2, timeout=45), ENTS_GLOBAL),
                                      "OilPrice.com", GLOBAL_TAGS, TAGMAP_G, STOP_G, cutoff))
    # Two more global oil news feeds (added 20 Dec 2026, same global rules). World Oil's feed has no dates, so the date
    # is read from the link.
    run("Rigzone", lambda: make_rows(rss_items(get("https://www.rigzone.com/news/rss/rigzone_latest.aspx", tries=2, timeout=45), ENTS_GLOBAL),
                                     "Rigzone", GLOBAL_TAGS, TAGMAP_G, STOP_G, cutoff))
    run("WorldOil", lambda: make_rows(dated_by_link(rss_items(get("https://www.worldoil.com/rss?feed=news", tries=2, timeout=45), ENTS_GLOBAL)),
                                      "World Oil", GLOBAL_TAGS, TAGMAP_G, STOP_G, cutoff))
    # second partition: Nigerian feeds
    ng = []

    def ngfeed(name, url, src):
        return lambda: [r for r in make_rows(rss_items(get(url, tries=2, timeout=45), ENTS), src, ALLOWED_N, TAGMAP_N, STOP_N, cutoff)]

    def ngwp(name, url, src):
        return lambda: make_rows(wp_items(url), src, ALLOWED_N, TAGMAP_N, STOP_N, cutoff)

    feeds = [("NM1", ngfeed, "https://nairametrics.com/feed/", "Nairametrics"),
             ("NM2", ngfeed, "https://nairametrics.com/category/economy/feed/", "Nairametrics"),
             ("NM3", ngfeed, "https://nairametrics.com/category/market-news/feed/", "Nairametrics"),
             ("NM4", ngfeed, "https://nairametrics.com/category/energy/feed/", "Nairametrics"),
             ("BD1", ngwp, "https://businessday.ng/wp-json/wp/v2/posts?per_page=100&orderby=date&order=desc&_fields=date,link,title", "BusinessDay"),
             ("BD2", ngwp, "https://businessday.ng/wp-json/wp/v2/posts?categories=1023&per_page=100&orderby=date&order=desc&_fields=date,link,title", "BusinessDay"),
             ("BD3", ngwp, "https://businessday.ng/wp-json/wp/v2/posts?categories=229502&per_page=100&orderby=date&order=desc&_fields=date,link,title", "BusinessDay"),
             ("PT1", ngfeed, "https://www.premiumtimesng.com/feed", "Premium Times"),
             ("PT2", ngfeed, "https://www.premiumtimesng.com/category/business/feed", "Premium Times"),
             ("NGX", ngfeed, "https://ngxgroup.com/feed/", "NGX Group"),
             ("NA1", ngfeed, "https://nationalaccordnewspaper.com/feed/", "National Accord"),
             ("HT1", ngfeed, "https://ng.headtopics.com/rss", "Head Topics Nigeria")]
    before = len(rows)
    for name, kind, url, src in feeds:
        run(name, kind(name, url, src))
    ng = rows[before:]
    del rows[before:]

    def unemp(url, src):
        def f():
            out = []
            for d, h, link in wp_items(url):
                if not h or not link or d is None:
                    continue
                hl = h.lower()
                if not has_any(hl, UNEMP_NIG) or has_any(hl, UNEMP_FOREIGN) or has_any(hl, STOP_N):
                    continue
                rank = 2 if "rate" in hl and ("nbs" in hl or "%" in hl) else 3
                out.append({"s": d.isoformat(), "e": d.isoformat(), "g": "|Unemployment|", "c": cause_for(h), "u": link, "src": src, "r": rank})
            return out
        return f
    q = "search=unemployment&search_columns=post_title&per_page=100&orderby=date&order=desc&after=2021-01-01T00:00:00&_fields=date,link,title"
    before = len(rows)
    run("UnempNM", unemp("https://nairametrics.com/wp-json/wp/v2/posts?" + q, "Nairametrics"))
    run("UnempBD", unemp("https://businessday.ng/wp-json/wp/v2/posts?" + q, "BusinessDay"))
    un, seen = [], set()
    for r in rows[before:]:
        if r["c"] not in seen:
            seen.add(r["c"])
            un.append(r)
    del rows[before:]
    for r in ng + un:
        if r["u"] in CURATED_DUP_URLS:
            continue
        r = localise(r)
        if r:
            rows.append(r)
    return rows, ok, bad


def build_events():
    path = D("events", "archive.json")
    arc = load(path, [])
    keys = {(r["u"], r["s"]) for r in arc}
    try:
        new, ok, bad = fetch_events()
    except Exception as e:
        new, ok, bad = [], [], ["all (%s)" % str(e)[:80]]
    added = []
    for r in new:
        for f in ("c", "src", "u", "g"):
            r[f] = re.sub(r"[\r\n\u00a6\u00b6]+", " ", r[f] or "").strip()
        k = (r["u"], r["s"])
        if k in keys or not r["u"]:
            continue
        keys.add(k)
        arc.append(r)
        added.append(r)
    if added:
        arc.sort(key=lambda r: (r["s"], -r["r"]), reverse=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(arc, f, ensure_ascii=False, indent=0)
            f.write("\n")
    STATUS["events"] = "%d rows, %d new; feeds ok: %s%s" % (len(arc), len(added), ", ".join(ok), ("; failed: " + ", ".join(bad)) if bad else "")
    arc_sorted = sorted(arc, key=lambda r: (r["s"], -r["r"]), reverse=True)
    return "\u00b6".join("\u00a6".join([r["s"], r["e"], r["g"], r["c"], r["u"], r["src"], str(r["r"])]) for r in arc_sorted)


# ---------------------------------------------------------------- main
def main():
    series = {}
    for k in LIVE:
        series[k] = live_series(k)
    series["gdpg"] = s_gdpg()
    series["gdpc"] = s_gdpc(series["fx"])
    series["theft"] = s_theft()
    series["powG"] = s_powg()
    series["faac"], series["faacG"] = s_faac()
    text = "~".join(k + ":" + ";".join(d + "," + v for d, v in series[k]) for k in ORDER)
    events = build_events()
    ch1 = write_if_changed(D("series.txt"), text)
    ch2 = write_if_changed(D("events.txt"), events)
    meta = load(D("meta.json"), {})
    if ch1 or ch2 or "asof" not in meta:
        meta["asof"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta["status"] = STATUS
    save(D("meta.json"), meta, compact=False)
    for k, v in STATUS.items():
        print("%-7s %s" % (k, v))
    print("series.txt changed" if ch1 else "series.txt unchanged", "/", "events.txt changed" if ch2 else "events.txt unchanged")


if __name__ == "__main__":
    main()
