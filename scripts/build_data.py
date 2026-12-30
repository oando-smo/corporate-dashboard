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
  events     data/events/archive.json plus the news sites in FEEDS below; news_rules.py decides what each headline is about,
             its category and its score, and joins the same story from several publishers. New headlines are added to the
             archive so nothing ages out. data/events/notes.json holds hand written, sourced notes for turning points.
"""
import html, io, json, os, re, time, urllib.error, urllib.parse, urllib.request, zipfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

import news_rules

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
def get(url, tries=3, accept="*/*", timeout=60, binary=False, ua=None):
    last = None
    for i in range(tries):
        name = ua or (SITE_UA if "eia.gov/" in url else UA)
        req = urllib.request.Request(url, headers={"User-Agent": name, "Accept": accept})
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
    q = res["indicators"]["quote"][0]
    out = []
    for t, c in zip(res["timestamp"], q["close"]):
        if c is None:
            continue
        # each bar starts at midnight in New York, so the date is read there; one fixed offset put summer days a day early
        d = datetime.fromtimestamp(t, ZoneInfo("America/New_York")).date().isoformat()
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
    return drop_spikes(dedup_sorted(out))


def drop_spikes(rows):
    """Leave out a single reading more than 25% away from the days on both sides when those two agree within 10%.
    The exchange's feed holds two (17 Feb 2014 and 23 Apr 2014). Real moves last, so they are kept."""
    far = lambda a, b: abs(a / b - 1)
    return [r for i, r in enumerate(rows) if not (0 < i < len(rows) - 1 and far(rows[i + 1][1], rows[i - 1][1]) < .10
            and far(r[1], rows[i - 1][1]) > .25 and far(r[1], rows[i + 1][1]) > .25)]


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
    """FAAC monthly communiques from the Federal Ministry of Information. Adds the months not held yet."""
    try:
        posts = jget("https://fmino.gov.ng/wp-json/wp/v2/posts?search=FAAC&per_page=100&_fields=date,link,title,content")
        have = {r[0] for r in seed("faac")["rows"]}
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
            if d in have or d < "2025-12-01":  # a month that was skipped and released late is still added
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


def tidy(t, ents):
    if t is None:
        return None
    for a, b in ents:
        t = t.replace(a, b)
    return t.strip()


# What a headline is about, whether it is shown, its category and score all come from news_rules.py.
SKIP_URLS = {"https://nairametrics.com/2020/03/20/devaluation-is-here-as-cbn-sells-dollars-at-n380-usd/",
             "https://www.vanguardngr.com/2017/09/nigeria-exits-recession-economy-grows-0-6-q2-data/",
             "https://nairametrics.com/2017/04/22/cbns-new-fx-window-for-investors-and-exporters-explained/",
             "https://en.wikipedia.org/wiki/Occupy_Nigeria"}
WP = "/wp-json/wp/v2/posts?%sper_page=100&orderby=date&order=desc&_fields=date,link,title"

# name in meta.json, address, publisher shown on the page, kind (rss, atom10 = CBN's dates, wp = WordPress API)
FEEDS = [
    # world oil market
    ("EIA", "https://www.eia.gov/rss/todayinenergy.xml", "EIA Today in Energy", "rss"),
    ("EIApress", "https://www.eia.gov/rss/press_rss.xml", "US Energy Information Administration", "rss"),
    ("OilPrice", "https://oilprice.com/rss/main", "OilPrice.com", "rss"),
    ("Rigzone", "https://www.rigzone.com/news/rss/rigzone_latest.aspx", "Rigzone", "rss"),
    ("WorldOil", "https://www.worldoil.com/rss?feed=news", "World Oil", "rss"),
    ("OGJ", "https://www.ogj.com/__rss/website-scheduled-content.xml?input=%7B%22sectionAlias%22%3A%22general-interest%22%7D", "Oil & Gas Journal", "rss"),
    ("Hellenic", "https://www.hellenicshippingnews.com/category/oil-energy/oil-companies-news/feed/", "Hellenic Shipping News", "rss"),
    ("BOE", "https://boereport.com/feed/", "BOE Report", "rss"),
    ("GuardianUK", "https://www.theguardian.com/business/oil/rss", "The Guardian (UK)", "rss"),
    ("gCaptain", "https://gcaptain.com/feed/", "gCaptain", "rss"),
    ("Investing", "https://www.investing.com/rss/news_11.rss", "Investing.com", "rss"),
    # Nigeria: institutions and national business press
    ("CBN", "https://www.cbn.gov.ng/api/rssfeed/newsfeed", "Central Bank of Nigeria", "atom10"),
    ("NGX", "https://ngxgroup.com/feed/", "NGX Group", "rss"),
    ("NM1", "https://nairametrics.com/feed/", "Nairametrics", "rss"),
    ("NM2", "https://nairametrics.com/category/economy/feed/", "Nairametrics", "rss"),
    ("NM3", "https://nairametrics.com/category/market-news/feed/", "Nairametrics", "rss"),
    ("NM4", "https://nairametrics.com/category/energy/feed/", "Nairametrics", "rss"),
    ("BD1", "https://businessday.ng" + WP % "", "BusinessDay", "wp"),
    ("BD2", "https://businessday.ng" + WP % "categories=1023&", "BusinessDay", "wp"),
    ("BD3", "https://businessday.ng" + WP % "categories=229502&", "BusinessDay", "wp"),
    ("BD4", "https://businessday.ng" + WP % "categories=1045&", "BusinessDay", "wp"),
    ("PT1", "https://www.premiumtimesng.com/feed", "Premium Times", "rss"),
    ("PT2", "https://www.premiumtimesng.com/category/business/feed", "Premium Times", "rss"),
    ("ThisDay", "https://www.thisdaylive.com/feed/", "ThisDay", "rss"),
    ("Punch", "https://punchng.com/topics/business/feed/", "Punch", "rss"),
    ("Vanguard", "https://www.vanguardngr.com/category/business/feed/", "Vanguard", "rss"),
    ("DailyTrust", "https://dailytrust.com/feed/", "Daily Trust", "rss"),
    ("Tribune", "https://tribuneonlineng.com/category/business/feed/", "Tribune Online", "rss"),
    ("NAN", "https://nannews.ng/category/economy/feed/", "News Agency of Nigeria", "rss"),
    ("BizPost", "https://businesspost.ng/feed/", "Business Post", "rss"),
    ("Whistler", "https://thewhistler.ng/category/business/feed/", "The Whistler", "rss"),
    ("DailyPost", "https://dailypost.ng/category/business/feed/", "Daily Post", "rss"),
    ("InvKing", "https://investorsking.com/feed/", "Investors King", "rss"),
    ("MktForces", "https://dmarketforces.com/feed/", "MarketForces Africa", "rss"),
    ("NatAccord", "https://nationalaccordnewspaper.com/feed/", "National Accord", "rss"),
    # Nigeria: oil, gas and power trade press
    ("AfrOilGas", "https://africaoilgasreport.com/feed/", "Africa Oil+Gas Report", "rss"),
    ("Majorwaves", "https://majorwavesenergyreport.com/feed/", "Majorwaves Energy Report", "rss"),
    ("EnergyFocus", "https://energyfocusreport.com/feed/", "Energy Focus Report", "rss"),
    ("SweetCrude", "https://sweetcrudereports.com/feed/", "SweetCrude Reports", "rss"),
    # collections, used only when no publisher above carried the story
    ("AllAfrica", "https://allafrica.com/tools/headlines/rdf/petroleum/headlines.rdf", "AllAfrica", "rss"),
    ("HeadTopics", "https://ng.headtopics.com/rss", "Head Topics Nigeria", "rss"),
    # jobs stories are rare, so the publisher is asked for every headline on unemployment since 2021
    ("Unemp", "https://nairametrics.com" + WP % "search=unemployment&search_columns=post_title&after=2021-01-01T00:00:00&", "Nairametrics", "wp"),
]


def item_date(stamp, link):
    """Day of publication from the feed's own date (RSS or ISO form), else from the address."""
    s = (stamp or "").strip()
    m = re.match(r"(20\d\d)-(\d\d)-(\d\d)", s)
    if m:
        return date(*map(int, m.groups()))
    m = re.search(r"\b(\d{1,2}) (%s)[a-z]* (20\d\d)" % "|".join(MON3), s)
    if m:
        return date(int(m.group(3)), MON3.index(m.group(2)) + 1, int(m.group(1)))
    m = re.search(r"/(20\d\d)/(\d\d)/(\d\d)/", link or "")
    if m:
        try:
            return date(*map(int, m.groups()))
        except ValueError:
            pass
    return None


def feed_items(url, kind):
    if kind == "wp":
        return [(item_date(p.get("date"), p.get("link")), (p.get("title") or {}).get("rendered"), p.get("link"))
                for p in json.loads(get(url, tries=2, timeout=45, accept="application/json", ua=SITE_UA))]
    text = get(url, tries=2, timeout=45, ua=SITE_UA)
    out = []
    for c in re.split(r"<item[ >]", text)[1:]:
        head = re.search(r"<title[^>]*>(.*?)</title>", c, re.S)
        link = re.search(r"<link[^>]*>(.*?)</link>", c, re.S)
        stamp = re.search(r"updated>(.*?)</a10:updated>" if kind == "atom10" else r"<(?:pubDate|dc:date)[^>]*>(.*?)</", c, re.S)
        link = tidy(link.group(1), ENTS) if link else None
        out.append((item_date(tidy(stamp.group(1), ENTS) if stamp else None, link), tidy(head.group(1), ENTS) if head else None, link))
    if not out:
        raise RuntimeError("no items in the feed")
    return out


def fetch_events():
    """Read every feed at the same time. A feed that fails is reported and skipped; the rest carry on."""
    from concurrent.futures import ThreadPoolExecutor
    cutoff = TODAY - timedelta(days=60)
    rows, ok, bad = [], [], []

    def one(f):
        try:
            return f, feed_items(f[1], f[3]), None
        except Exception as e:
            return f, [], str(e)[:60]

    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(one, FEEDS))
    for (name, url, src, kind), items, err in results:
        if err:
            bad.append("%s (%s)" % (name, err))
            continue
        n = 0
        for d, head, link in items:
            if d is None or not head or not link or link in SKIP_URLS or d > TODAY + timedelta(days=1):
                continue
            if d < cutoff and name != "Unemp":
                continue
            if src == "AllAfrica":
                if not head.startswith("Nigeria: "):
                    continue
                head = head[9:]
            k = news_rules.classify(head, src)
            if not k or k[2] < news_rules.MIN_SCORE:
                continue
            iso = min(d, TODAY).isoformat()
            rows.append({"s": iso, "e": iso, "g": "|" + "|".join(k[1]) + "|", "c": news_rules.clean(head), "u": link, "src": src, "r": 3})
            n += 1
        ok.append("%s %d" % (name, n))
    return rows, ok, bad


def thin(rows):
    """Every note stays. Headlines from the last 120 days all stay; for earlier months the four strongest of each
    series tag are sent to the page, which keeps the file small. The archive keeps everything."""
    recent = (TODAY - timedelta(days=120)).isoformat()
    keep, per = [], {}
    for r in sorted(rows, key=lambda r: -r["score"]):
        if r["kind"] != "h" or r["s"] >= recent:
            keep.append(r)
            continue
        ks = [(t, r["s"][:7]) for t in r["g"].strip("|").split("|")]
        if any(per.get(k, 0) < 4 for k in ks):
            for k in ks:
                per[k] = per.get(k, 0) + 1
            keep.append(r)
    return keep


def build_events():
    path = D("events", "archive.json")
    arc = load(path, [])
    keys = {(r["u"], r["s"]) for r in arc}
    urls = {r["u"] for r in arc if r["r"] == 3}
    try:
        new, ok, bad = fetch_events()
    except Exception as e:
        new, ok, bad = [], [], ["all (%s)" % str(e)[:80]]
    added = []
    for r in new:
        for f in ("c", "src", "u", "g"):
            r[f] = re.sub(r"[\r\n\u00a6\u00b6]+", " ", r[f] or "").strip()
        if (r["u"], r["s"]) in keys or r["u"] in urls:
            continue
        keys.add((r["u"], r["s"]))
        urls.add(r["u"])
        arc.append(r)
        added.append(r)
    if added:
        arc.sort(key=lambda r: (r["s"], -r["r"]), reverse=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(arc, f, ensure_ascii=False, indent=0)
            f.write("\n")
    notes = load(D("events", "notes.json"), [])
    for r in notes:
        r["note"] = 1
    show = thin(news_rules.prepare(arc + notes))
    show.sort(key=lambda r: (r["s"], r["score"], r["u"]), reverse=True)
    STATUS["events"] = "%d in the archive, %d new, %d shown (%d notes); feeds ok: %s%s" % (
        len(arc), len(added), len(show), sum(1 for r in show if r["kind"] != "h"), ", ".join(ok), ("; failed: " + ", ".join(bad)) if bad else "")
    clean = lambda x: re.sub(r"[\r\n\u00a6\u00b6]+", " ", str(x or "")).strip()
    # fields: start, end, tags, text, link, publisher, rank, category, score, publishers that carried it, n = note, p = note used only in a comment, h = headline; readings the note is for
    return "\u00b6".join("\u00a6".join(clean(x) for x in (r["s"], r["e"], r["g"], r["c"], r["u"], r["src"], r["r"], r["cat"], r["score"], r["n"], r["kind"], r.get("pin", "")))
                         for r in show)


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
