"""News rules for the Corporate Development Statistics site: what each headline is about, whether it belongs on the site,
how much it matters, and which headlines are the same story.

build_data.py calls prepare(archive) on every build. The archive itself is never changed by these rules, so a better rule
improves old headlines as well as new ones.

A row goes in as {"s","e","g","c","u","src","r"} and comes out with:
  g      series tags, "|FX|Reserves|", which decide the pages it shows on
  cat    the category shown beside the headline, e.g. "Naira", "OPEC+", "Oil output"
  score  0 to 100, how much the headline matters to that page
  n      how many publishers carried the story

Landmark notes (rank 1 or 2, and the sourced chronology rows) keep the tags they were given by hand.
"""
import html, re
from datetime import date

# ------------------------------------------------------------------ text
_ENT = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u00a0": " ", "\u202f": " ", "\u2011": "-"}
_ZW = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\u00ad]")
_LEAD = re.compile(r"^(?:breaking(?: news)?|just in|updated?|exclusive|video|photos?|live|analysis|infographic|report)\s*[:|\-\u2013\u2014]+\s*", re.I)
_TAIL = re.compile(r"\s*(?:[|\u2013\u2014-]\s*(?:punch(?: newspapers)?|vanguard(?: news)?|thisday(?:live)?|daily trust|businessday(?: ng)?|nairametrics|premium times|the whistler.*|daily post.*|reuters|report|experts?|analysts?))\s*$", re.I)
_PROPER = ("nigeria nigerian brent libya libyan iran iranian iraq oando tinubu buhari jonathan dangote russia russian saudi opec eia "
           "pakistan israel ukraine china chinese europe european asia asian africa african kuwait venezuela").split()


def clean(h):
    """A headline as the reader should see it: no hidden characters, plain quotes, no BREAKING prefix or publisher suffix."""
    h = html.unescape(html.unescape(h or ""))
    h = _ZW.sub("", h)
    for a, b in _ENT.items():
        h = h.replace(a, b)
    h = re.sub(r"<[^>]+>", "", h)
    h = re.sub(r"\s+", " ", h).strip()
    h = re.sub(r"\b(N|\u20a6|\$)(\d{1,3}) (\d{1,3})(trn|tn|bn|m)\b", r"\1\2.\3\4", h)  # BusinessDay drops the point: "N1 2trn"
    prev = None
    while prev != h:
        prev = h
        h = _TAIL.sub("", _LEAD.sub("", h)).strip()
    if h.endswith("."):
        h = h[:-1]
    return h[:1].upper() + h[1:]


def clause(c):
    """A hand written note as the second half of a sentence: names keep their capital, other openings are lower case."""
    first = c.strip()[:1]
    c = clean(c)
    c = first + c[1:]
    c = re.sub(r"\b(%s)\b" % "|".join(_PROPER), lambda m: m.group(0).upper() if m.group(0) in ("opec", "eia") else m.group(0).capitalize(), c)
    c = re.sub(r"\bthe united states\b", "the United States", c)
    c = re.sub(r"\bpresident (?=[A-Z])", "President ", c)
    return c


def _rx(*parts):
    return re.compile("|".join("(?:%s)" % p for p in parts), re.I)


# ------------------------------------------------------------------ what does not belong on the site
NOISE = _rx(r"\b(?:bitcoin|crypto\w*|solana|ethereum|blockchain|stablecoins?|memecoin|token|airdrop|pi network|usdt)\b",
            r"\b(?:horoscope|bbnaija|nollywood|premier league|super eagles|wedding|obituary|burial|scholarship|essay|quiz)\b",
            r"\b(?:congratulat\w+|birthday|condol\w+|coronation of|courtesy visit|valedictory|bags? award|wins? award|awards? (?:night|ceremony))\b",
            r"\b(?:vacanc\w+|recruitment|internship|webinar|workshop|seminar|training programme)\b",
            r"\b(?:top \d+|\d+ (?:most|best|things|ways|reasons|tips)|how to|what you (?:need|should) know|here (?:are|is)|full list|see list|list of|meet the)\b",
            r"\bstock picks?\b", r"\bmid-?day trading\b", r"\b(?:sounds?|rings?) (?:the )?(?:ngx|closing|opening|gong|bell)\b", r"\bgong\b",
            r"\bnaira (?:abuse|mutilat\w+|spraying|card|notes? (?:abuse|mutilat\w+))\b", r"\bspraying naira\b", r"\bclean naira\b",
            r"\b(?:fined?|arrest\w*|jail\w*|convict\w*|remand\w*|fraud\w*|scam\w*|kidnap\w*)\b.*\bnaira\b", r"\bmillion naira\b",
            r"\b(?:visa|pilgrim\w*|hajj|umrah|airfares?|air fares?|transport fare)\b", r"\btender(?:s)? for\b", r"\binvitation to\b",
            r"\bsponsored\b", r"\brate today\b", r"\bbest[- ]performing\b", r"\btrading restrictions\b",
            r"^(?:world crude prices|petrodata rig count|(?:us )?(?:petroleum )?(?:imports|exports) (?:of crude|from source).*|us (?:crude|natural gas|product)\w* (?:prices|storage|stocks))$", r"\bpress release\b", r"\bnotice of\b", r"\bnotification of\b",
            r"\bdealing by insider\b", r"\bclosed period\b", r"\bannual general meeting\b")
OPINION = _rx(r",?\s+by\s+(?:[A-Z][\w.'-]+\s+){1,3}[A-Z][\w.'-]+$", r"^(?:opinion|editorial|letter|column|op-ed)\b", r"\b(?:opinion|editorial)\s*:")
OPINION_CS = re.compile(r",?\s+[Bb]y\s+(?:[A-Z][\w.'-]+\s+){1,3}[A-Z][\w.'-]+$")
SOFT = _rx(r"\?$", r"^(?:read|see|meet|this chart|why|how|what|when|where|who|is|are|can|will|should|does|do|could|inside|beyond|dissecting|understanding|rethinking)\b",
           r"\b(?:questions?|must|needs? to|should|lessons?|quiet(?:ly)?|the case for|time to|not enough|won't fix)\b")
POLITICKING = _rx(r"\b(?:atiku|peter obi|\bobi\b|kwankwaso|adc|lp|pdp|apc|candidate|campaign)\b", r"\b(?:pledges?|vows?|promises?|reaffirms?|urges?|tasks|commend\w*|hails?|lauds?|praises?|seeks?|calls? for|decr(?:y|ies)|slams?|blasts?|faults?|first lady)\b")
CAMPAIGN = re.compile(r"\b(?:atiku|peter obi|obi|kwankwaso|adc|sowore)\b", re.I)
PAPERS = re.compile(r"\b(?:communiqu|personal statements?|monetary policy (?:committee|decision|rate)|mpc|economic report|exchange rate policy|foreign exchange market)", re.I)
ACADEMIC = re.compile(r"\b(?:evidence from|nexus|determinants|garch|panel data|empirical|asymmetr\w+|spillovers?|a review of|role of|framework)\b", re.I)

STATES = ("abia adamawa akwa anambra bauchi bayelsa benue borno ebonyi edo ekiti enugu gombe imo jigawa kaduna kano katsina kebbi kogi kwara "
          "lagos nasarawa ogun ondo osun oyo plateau sokoto taraba yobe zamfara").split()
GOVERNORS = ("sanwo-olu makinde zulum uba sani mbah otti soludo okpebholo obaseki fubara wike adeleke aiyedatiwa oborevwori uzodimma uzodinma "
             "abdulrazaq abdulazaq kefas ododo alia fintiri eno abiodun oyebanji nwifuru namadi bago mutfwang radda bala mohammed inuwa buni "
             "dauda lawal aliyu nasir idris abba yusuf umo diri").split()
STATE_RX = re.compile(r"\b(?:%s|cross river|akwa ibom|niger state|rivers state|delta state|%s)\b" % ("|".join(STATES), "|".join(
    g for g in GOVERNORS if g not in ("uba", "sani", "bala", "mohammed", "inuwa", "eno", "umo", "alia", "lawal", "nasir", "idris", "abba", "yusuf", "dauda", "aliyu", "bago"))), re.I)
STATE_WORDS = re.compile(r"\b(?:state (?:government|assembly|house of assembly|governor|budget)|house of assembly|assembly (?:passes|raises)|governor|gov\.?|commissioner|local government chair\w*|council chairman)\b", re.I)
FEDERAL = re.compile(r"\b(?:fg|fgn|federal|national assembly|n'assembly|nass|senate|senators?|reps|house of representatives|tinubu|buhari|jonathan|yar'adua|"
                     r"president|presidency|finance minist\w+|budget office|edun|bagudu|oyedele|okonjo\w*|adeosun|zainab ahmed|mtef|mdas?|nigeria(?:'s|n)?|dmo|cbn|nnpc\w*|fec)\b", re.I)
FOREIGN = re.compile(r"\b(?:ghana\w*|kenya\w*|egypt\w*|south afric\w+|ethiopia\w*|uganda\w*|tanzania\w*|zambia\w*|zimbabwe\w*|angola\w*|senegal\w*|rwanda\w*|cameroon\w*|"
                     r"gabon\w*|guyana\w*|equatorial guinea|malaysia\w*|indonesia\w*|norway|norwegian|mauritania\w*|somalia\w*|liberia\w*|sierra leone|chad|bangladesh|sri lanka|cote d'ivoire|ivory coast|malawi\w*|mozambique\w*|morocc\w+|algeria\w*|tunisia\w*|benin republic|togo\w*|niger republic|congo\w*|namibia\w*|botswana\w*|sudan\w*|"
                     r"argentin\w*|turkey|turkish|brazil\w*|india\w*|china\w*|chinese|japan\w*|uk|britain|british|germany?|france|euro ?zone|canada|canadian|australia\w*|pakistan\w*|"
                     r"us|u\.s\.|fed(?:eral reserve)?|fed's|bank of england|ecb|ecowas|african?|africa's|global(?:ly)?|world(?:'s)?)\b", re.I)
NIGERIA = re.compile(r"\b(?:nigeria\w*|naira|fg|cbn|nbs|nnpc\w*|nuprc|nmdpra|nerc|ngx|nse|dangote|tinubu|buhari|cardoso|emefiele|sanusi|abuja|lagos|discos?|gencos?|tcn|niso|dmo|faac|nlc|tuc|"
                     r"niger delta|otedola|oando|seplat|aradel|bonga|forcados|bonny|escravos|warri|port harcourt|nass|firs|nrs|neiti|dpr|mpc|\u20a6|n\d)", re.I)
OTHER_GOODS = re.compile(r"\b(?:palm|cooking oil|vegetable oil|edible|groundnut|soya|rice|cocoa|maize|wheat|sugar|film|music|passports?|lithium|gold|steel|cement|"
                         r"cassava|cotton|fertili[sz]er|vaccine|pharma\w*|livestock|poultry|fish|shea|tomato|essential oils?|oil and gas free zone)\b", re.I)

# ------------------------------------------------------------------ categories
OIL = r"\b(?:oil|crude|petroleum|barrels?|bpd|b/d|mbpd|brent|wti|opec\+?|tankers?|gasoline|diesel|refiner\w*|shale|rig count|fuel)\b"

# name shown, tags it feeds, what the headline must say, what it must also say, what rules it out, starting score
GLOBAL_CATS = [
    ("OPEC+", ["Brent", "GlobalProduction"], r"\bopec\+?\b|\b(?:saudi|producer group|producer alliance)\b.*\b(?:cut|cuts|quota|output|production|capacity)\b", OIL, None, 62),
    ("Conflict and sanctions", ["Brent", "GlobalProduction"], r"\b(?:iran\w*|hormuz|houthis?|red sea|sanction\w*|blockade|war|strikes?|attacks?|attacked|missiles?|drones?|ceasefire|truce|"
     r"embargo|venezuela\w*|libya\w*|iraq\w*|kuwait\w*|cuba|ukrain\w+|russia\w*|gaza|israel\w*|force majeure)\b", OIL, r"\b(?:lng|gas prices?|natural gas|coal|uranium)\b", 58),
    ("Demand", ["Brent", "GlobalConsumption"], r"\b(?:demand|consumption|consume[sd]?|imports?|buyers|buying|travel season|jet fuel|driving season)\b", OIL, r"\b(?:lng|natural gas|electricity|power demand|coal)\b", 58),
    ("Stocks", ["Brent", "GlobalProduction", "GlobalConsumption"], r"\b(?:inventor\w+|stockpiles?|crude stocks?|oil stocks|stocks (?:rise|fall|drop|draw|build)\w*|petroleum reserve|spr|storage)\b", OIL, r"\b(?:natural gas|gas storage|stock market|shares)\b", 56),
    ("Supply", ["GlobalProduction"], r"\b(?:output|production|produces?|pumps?|supply|supplies|rig counts?|rigs?|drill\w*|shale|refiner(?:y|ies)|refining|exports?|pipeline|oilfields?|barrels a day|capacity)\b", OIL, r"\b(?:lng|natural gas|biofuel|uranium|copper)\b", 54),
    ("Forecasts", ["Brent", "GlobalProduction", "GlobalConsumption"], r"\b(?:forecasts?|outlook|glut|surplus|deficit|predicts?|expects?|sees|eia|iea|steo|goldman|citi|jp ?morgan|rbc|hsbc|morgan stanley|bank of america|poll)\b", OIL, r"\b(?:natural gas|gas prices?|lng)\b", 54),
    ("Oil price", ["Brent"], r"\b(?:brent|wti|(?:oil|crude)(?: futures| prices?)?\b.*\b(?:prices?|rises?|rose|falls?|fell|slips?|gains?|jumps?|surges?|slides?|steady|settles?|drops?|climbs?|tumbles?|plunges?|rall\w+|stabili[sz]e|high|low|\$\s?\d+)|oil prices?|crude prices?)\b", OIL, r"\b(?:retail|pump price|gas prices?)\b", 54),
]
GLOBAL_OFF = re.compile(r"\b(?:crop|canola|cattle|potash|carbon tax|carbon capture|hydrogen|solar|wind farms?|nuclear|ev sales|dividend|quarterly results|earnings call|acquires?|acquisition|merger|"
                        r"names? (?:new )?(?:ceo|cfo|chief)|appoints?|appointment|wells? licensed|land sale|job|jobs|lawsuit|pipeline protest|first nations?|alberta|saskatchewan|b\.c\.|british columbia|trans mountain|"
                        r"keystone|enbridge|tc energy|suncor|cenovus|imperial oil|canadian natural|methane|emissions|climate|bunker|lng|landman|chocolate|ftse|dow jones|s&p|wall street|"
                        r"research and markets|pengrowth|\binc\b|\bcorp\b|\bltd\b|energy trust|drilling contractors|supertanker rates|dry bulk|containers?|crew|seafarers?|navy orders|imo)\b", re.I)

NIGERIA_CATS = [
    ("Theft and pipelines", ["OilTheft", "NigeriaProduction"], r"\b(?:(?:oil|crude) (?:theft|thieves|losses|bunkering)|illegal refin\w+|stolen (?:crude|oil|petroleum)|pipelines? (?:vandal\w*|attack\w*|explo\w+|blast|leaks?|surveillance|sabotage|breach\w*)|(?:vandal\w*|blow\w* up|blew up|attack\w*) .*pipelines?|bunker(?:ers|ing)|tantita|suspected stolen)\b", None, r"\b(?:power|electricity|transmission|gas pipeline deal)\b", 58),
    ("Reserves", ["Reserves", "FX"], r"\b(?:(?:external|foreign|fx|forex|gross|foreign exchange|net) reserves?|import cover)\b", None, None, 62),
    ("Revenue sharing", ["Budget"], r"\b(?:faac|federation account|revenue (?:allocation|sharing) (?:formula)?|derivation fund|fg,? states(?:,| and) (?:and )?(?:lgs?|lgas?|local gov\w*|councils?))\b", None, None, 60),
    ("Power", ["Power"], r"\b(?:electricity|national grid|power grid|grid (?:collapse\w*|disturbance|restor\w+)|power (?:sector|generation|supply|plants?|outage\w*)|megawatts?|\d ?mw\b|discos?|gencos?|nerc|nbet|niso|transmission company|tcn|blackouts?)\b", None, r"\b(?:power purchase of|power rotation|solar panels? import|inverter)\b", 54),
    ("Jobs", ["Unemployment"], r"\b(?:unemploy\w+|underemploy\w+|jobless\w*|labou?r force|job (?:losses|cuts|creation)|minimum wage|lay ?offs?)\b", None, None, 54),
    ("Interest rates", ["Inflation", "FX", "GDP"], r"\b(?:mpc|monetary policy|policy rate|benchmark (?:interest )?rate|interest rates?|\bmpr\b|cash reserve ratio|\bcrr\b|rate (?:cuts?|hikes?|decision|pause)|(?:cuts?|raises?|holds?|retains?|hikes?) (?:benchmark |policy |interest )?rates?)\b", None, None, 58),
    ("Inflation", ["Inflation"], r"\b(?:inflation(?:ary)?|consumer price|cpi|food prices?|cost of living|disinflation)\b", None, None, 58),
    ("Growth", ["GDP"], r"\b(?:gdp|gross domestic|economic growth|recession|per capita|pmi|economy (?:grows?|grew|expands?|expanded|contracts?|contracted|shrinks?|shrank|rebounds?|slows?)|growth (?:forecast|projection|outlook))\b", None, None, 56),
    ("Stock market", ["NGX"], r"\b(?:ngx|nse|nigerian (?:exchange|stocks?|equities)|all-?share|stock market|equit(?:y|ies) (?:market|investors?|transactions)|equities|bourse|market cap\w*|capital market|asi)\b", None, r"\b(?:nse 30 csr)\b", 48),
    ("Oando", ["NGX", "NigeriaProduction"], r"\boando\b", None, None, 60),
    ("Fuel and refining", ["Subsidy"], r"\b(?:(?:fuel|petrol|pms|petroleum) (?:subsid\w+|prices?|pump prices?|imports?|supply|scarcity|queues|landing cost)|petrol|pump prices?|subsidy (?:removal|payments?|regime|savings|bill|claims|debts?)|pms|premium motor spirit|refiner(?:y|ies)|landing cost|subsid(?:y|ies|ised))\b", None, r"\b(?:electricity subsid\w+|fertili[sz]er|lithium|sugar refin\w+|gold refin\w+|farm\w*)\b", 54),
    ("Oil output", ["NigeriaProduction"], r"\b(?:(?:crude|oil)(?: and condensate)? (?:production|output|exports?|earnings|block\w*|field\w*|licen[cs]\w+|bid\w*|rigs?|terminals?)|(?:production|output|exports?|pumps?|quota) .*(?:crude|oil|barrels?|bpd|mbpd)|\d ?(?:mbpd|mmbpd|bpd)|barrels|opec(?:'s)? quota|bid round|marginal fields?|deepwater|oilfields?|fid|force majeure|nuprc|crude (?:grades?|buyers?|supply|cargo\w*|sales?|oil)|bonga|forcados)\b", OIL + r"|\b(?:nuprc|fid|deepwater|bonga|forcados)\b", None, 54),
    ("Naira", ["FX"], r"\b(?:naira|forex|foreign exchange|exchange rates?|fx (?:market|rate|gap|inflows?|turnover|liquidity|reforms?|backlog)|nfem|nafem|nafex|i&e|devalu\w+|parallel market|black market|dollar (?:demand|supply|rate)|bdcs?|dollar)\b", r"/\$|\$|dollar|exchange|forex|\bfx\b|foreign|nfem|nafem|nafex|naira (?:\w+ )?(?:appreciat|depreciat|weak|strength|gain|los|fall|fell|rise|rose|slid|slip|crash|stab|clos|trad|recover|rebound|cool|firm|record|outlook|hits|drop|float|devalu|steady|holds)|devalu|black market|parallel", r"\bnaira[- ]?(?:for|denominated) (?:loans?)\b|\bin naira terms\b", 50),
    ("Public debt", ["Budget"], r"\b(?:public debts?|debt (?:service|servicing|stock|burden|profile|office)|dmo|eurobonds?|(?:fg|federal government|nigeria)(?:'s)? (?:borrow\w*|debts?|bonds?|loans?)|borrowing plan|external debt|domestic debt|fgn (?:savings )?bonds?|treasury bills?|sukuk|world bank loans?)\b", None, None, 54),
    ("Revenue and tax", ["Budget"], r"\b(?:tax (?:revenues?|collection|reforms?|laws?|bills?|acts?)|(?:oil|non-?oil|government|federal|customs) revenues?|firs|nrs|\bvat\b|revenue (?:target|gaps?|shortfall))\b", None, None, 54),
    ("Federal budget", ["Budget"], r"\b(?:budgets?|budgetary|appropriation|mtef|fiscal deficit|capital (?:expenditure|projects)|recurrent expenditure|fiscal (?:policy|outlook))\b", None, r"\bbudget (?:hotel|travel|airline|phone|friendly)\b", 54),
]


def _comp(cats):
    return [(n, t, re.compile(a, re.I), re.compile(b, re.I) if b else None, re.compile(x, re.I) if x else None, s) for n, t, a, b, x, s in cats]


GLOBAL_CATS, NIGERIA_CATS = _comp(GLOBAL_CATS), _comp(NIGERIA_CATS)

GLOBAL_SOURCES = {"OilPrice.com", "Rigzone", "World Oil", "EIA Today in Energy", "EIA", "BOE Report", "Oil & Gas Journal", "Hellenic Shipping News",
                  "The Guardian (UK)", "gCaptain", "Investing.com", "US Energy Information Administration"}
# Better known or first hand publishers lead a story that several carried; aggregators come last.
SOURCE_PREF = {"US Energy Information Administration": 9, "EIA Today in Energy": 9, "EIA": 9, "NGX Group": 5, "Nairametrics": 8, "BusinessDay": 8, "Premium Times": 7,
               "OilPrice.com": 6, "BOE Report": 7, "Oil & Gas Journal": 7, "Hellenic Shipping News": 7, "The Guardian (UK)": 7, "ThisDay": 7, "Punch": 6, "Vanguard": 6,
               "Daily Trust": 6, "Africa Oil+Gas Report": 6, "Rigzone": 6, "Business Post": 5, "News Agency of Nigeria": 6, "Head Topics Nigeria": 0, "AllAfrica": 1}

OFFICIAL = re.compile(r"\b(?:nbs|cbn|nnpc\w*|nuprc|nmdpra|nerc|dmo|faac|opec\+?|eia|iea|imf|world bank|national assembly|senate|fec|supreme court|sec|fitch|moody's|s&p)\b", re.I)
TURN = re.compile(r"\b(?:record|highest|lowest|first (?:time|since|cut|hike)|since \d{4}|(?:year|month|decade)[- ](?:high|low)|all-time|collapses?|collapsed|signs?|signed|raises?|raised|cuts?|holds?|retains?|approves?|"
                  r"devalu\w+|floats?|removes?|scraps?|launches|begins|resumes|halts?|shuts?|hits|crosses|falls? below|exits?|rebas\w+|declares?|plunges?|surges?|soars?|shares? n[\d.]+)\b", re.I)
FIGURE = re.compile(r"\d")
DAILY = re.compile(r"\b(?:nigerian (?:equities|stocks|stock market)|all-?share index|ngx|naira|stock market|equities)\b.*\b(?:gains?|loses?|shed\w*|slips?|rises?|dips?|closes?|opens?|appreciat\w+|depreciat\w+|weakens?|strengthens?|trades?|up|down|holds|firms|slides?|recovers?|rebounds?)\b", re.I)
COMPANY = re.compile(r"\b(?:plc|shares?|bonus|dividend|rights issue|profit|h1|q[1-4]|9m|half-year|ceos?|directors?|chairman|insider|holdings?|bank(?:s|ing)?|insurance|csr)\b", re.I)


def _is_global(src, tags):
    return src in GLOBAL_SOURCES


def classify(headline, src):
    """(category, tags, score) for a raw headline, or None when it does not belong on the site."""
    h = clean(headline)
    if len(h) < 16 or NOISE.search(h) or ACADEMIC.search(h):
        return None
    if src == "Central Bank of Nigeria" and not PAPERS.search(h):
        return None  # its feed is a list of published papers; only policy decisions are news
    glob = _is_global(src, None)
    if glob and re.search(r"\bnigeria\w*\b|\bdangote\b", h, re.I) is None:
        if GLOBAL_OFF.search(h) or not re.search(OIL, h, re.I) or re.search(r"\bessential oils?|olive oil|palm oil\b", h, re.I):
            return None
        cats = GLOBAL_CATS
    else:
        cats = NIGERIA_CATS
        if not NIGERIA.search(h) and FOREIGN.search(h):
            return None
        if FOREIGN.search(h) and re.search(r"\b(?:ghana|kenya|egypt|south africa|ethiopia|uganda|zambia|angola|argentina|turkey)(?:'s|n|ian)? (?:inflation|economy|gdp|central bank|poverty|oil|currency|budget)", h, re.I):
            return None
    hits = []
    for name, tags, need, also, never, base in cats:
        if need.search(h) and (also is None or also.search(h)) and not (never and never.search(h)):
            hits.append((name, tags, base))
    if cats is NIGERIA_CATS:
        names = [x[0] for x in hits]
        if OTHER_GOODS.search(h):
            hits = [x for x in hits if x[0] not in ("Oil output", "Fuel and refining")]
        if re.search(r"\bdangote\b", h, re.I) and re.search(r"\b(?:ipo|shares?|listing|list|ngx|gdrs?|float|valuation|offer|investors?)\b", h, re.I):
            hits = [x for x in hits if x[0] != "Fuel and refining"]
            if "Stock market" not in names:
                hits.append(("Stock market", ["NGX"], 54))
        if "Reserves" in names:
            hits = [x for x in hits if not (x[0] == "Oil output" and not re.search(r"\b(?:oil|crude) (?:output|production)", h, re.I))]
        if "Interest rates" in names and not re.search(r"\b(?:cbn|mpc|mpr|monetary policy|central bank|policy rate|cardoso|emefiele|sanusi|godwin|nigeria\w*)\b", h, re.I):
            hits = [x for x in hits if x[0] != "Interest rates"]
        fed = bool(FEDERAL.search(h))
        state = bool(STATE_RX.search(h) or STATE_WORDS.search(h))
        if "Federal budget" in names:
            if state and not re.search(r"\b(?:fg|national assembly|senate|tinubu|buhari|president|federal)\b", h, re.I) or not fed:
                hits = [x for x in hits if x[0] != "Federal budget"]
        if not re.search(r"\b(?:nigeria\w*|fg|fgn|federal|government|dmo|cbn|tinubu|buhari|nnpc\w*|national assembly|senate|treasury bills?|world bank|imf|states?)\b", h, re.I):
            hits = [x for x in hits if x[0] != "Public debt"]   # a company's own borrowing
        if state:
            hits = [x for x in hits if x[0] not in ("Public debt", "Revenue and tax", "Growth", "Jobs") or fed]
        if "Growth" in names and not re.search(r"\bgdp\b|recession|econom(?:y|ic growth)|pmi|per capita|growth (?:forecast|projection|outlook)", h, re.I):
            hits = [x for x in hits if x[0] != "Growth"]
    if not hits:
        return None
    # "Nigeria" with a production word also belongs on the Nigeria oil production page, as in the Power BI rules
    tags = []
    for _, t, _ in hits:
        for x in t:
            if x not in tags:
                tags.append(x)
    name, _, base = hits[0]
    s = base + min(8, 4 * (len(hits) - 1))
    if FIGURE.search(re.sub(r"\b20\d\d\b", "", h)):
        s += 6
    if OFFICIAL.search(h):
        s += 8
    if TURN.search(h):
        s += 8
    if OPINION_CS.search(h) or OPINION.search(h):
        s -= 45
    if SOFT.search(h):
        s -= 14
    if POLITICKING.search(h):
        s -= 14
    if CAMPAIGN.search(h):
        s -= 14
    if cats is NIGERIA_CATS:
        if (STATE_RX.search(h) or STATE_WORDS.search(h)) and not re.search(r"\b(?:national grid|federal|fg|faac)\b", h, re.I):
            s -= 26 if name not in ("Theft and pipelines", "Fuel and refining") else 4
        if FOREIGN.search(h) and not re.search(r"\bnigeria", h, re.I):
            s -= 12
        if name in ("Stock market", "Naira") and DAILY.search(h) and not TURN.search(h):
            s -= 6
        if name == "Stock market" and COMPANY.search(h) and not re.search(r"\b(?:market cap|all-?share|dangote|oando)\b", h, re.I):
            s -= 12
    elif re.search(r"\b(?:profits?|results|stake|deal|contract|ceo|awarded|charter)\b", h, re.I):
        s -= 14
    return name, tags, max(0, min(100, s))


# ------------------------------------------------------------------ same story, several publishers
_STOP = set("a an and are as at be by for from has have in into is it its of on or over that the their this to was were will with after amid says say said new more than up "
            "nigeria nigerian nigerias s n as under off out not no year month week day per cent percent".split())


def tokens(h):
    h = h.lower().replace("\u20a6", "n").replace(",", "")
    h = re.sub(r"(\d)\s*(?:trillion|trn|tn)\b", r"\1tn", h)
    h = re.sub(r"(\d)\s*(?:billion|bn)\b", r"\1bn", h)
    h = re.sub(r"(\d)\s*(?:million|m)\b", r"\1m", h)
    out = set()
    for w in re.findall(r"[a-z0-9$.%/]+", h):
        w = w.strip("./")
        if not w or w in _STOP:
            continue
        if w.isalpha() and len(w) > 4:
            w = re.sub(r"(?:ing|ed|es|s)$", "", w)
        out.add(w)
    return out


def same_story(a, b):
    inter = a & b
    if len(inter) < 3:
        return False
    j = len(inter) / len(a | b)
    small = min(len(a), len(b))
    nums = [w for w in inter if re.search(r"\d", w) and not re.fullmatch(r"20\d\d", w)]
    return j >= 0.5 or (len(inter) >= 4 and len(inter) / small >= 0.7) or (nums and j >= 0.34) or (nums and len(inter) / small >= 0.6)


def _days(d):
    return date(int(d[:4]), int(d[5:7]), int(d[8:10])).toordinal()


def is_note(r):
    """Landmark notes and sourced chronology rows, written as a clause by hand; everything else is a raw headline."""
    if r.get("note"):
        return True
    if r["e"] != r["s"]:
        return True
    if r["r"] <= 2 and "|Unemployment|" != r["g"]:
        return True
    return r["src"].startswith("Wikipedia") or (r["r"] <= 2 and r["s"] < "2021-01-01")


NOTE_CAT = [("OilTheft", "Theft and pipelines"), ("Reserves", "Reserves"), ("Power", "Power"), ("Unemployment", "Jobs"), ("Inflation", "Inflation"), ("Budget", "Federal budget"),
            ("Subsidy", "Fuel and refining"), ("FX", "Naira"), ("NGX", "Stock market"), ("GDP", "Growth"), ("NigeriaProduction", "Oil output")]


def note_category(r):
    if any(t in r["g"] for t in ("|Brent|", "|GlobalProduction|", "|GlobalConsumption|")):
        c = classify("oil " + r["c"], "OilPrice.com")
        return c[0] if c else "Oil price"
    first = r["g"].strip("|").split("|")[0]
    return dict(NOTE_CAT).get(first, "Growth")


MIN_SCORE = 44          # below this a headline is not shown
JOBS_MIN = 34           # jobs stories are rare, so the bar is lower for them


def prepare(archive, min_score=MIN_SCORE):
    """Classify, score, drop what does not belong and join the same story from several publishers."""
    notes, heads = [], []
    for r in archive:
        if is_note(r):
            o = dict(r, c=clause(r["c"]), cat=r.get("cat") or note_category(r), score=96 - 4 * min(r["r"], 3), n=1, kind="p" if r.get("hide") else "n")
            notes.append(o)
            continue
        k = classify(r.get("h") or r["c"], r["src"])
        if not k or k[2] < 28:
            continue
        cat, tags, score = k
        heads.append(dict(r, c=clean(r.get("h") or r["c"]), g="|" + "|".join(tags) + "|", cat=cat, score=score, n=1, kind="h", _t=tokens(clean(r["c"]))))
    heads.sort(key=lambda r: (r["s"], SOURCE_PREF.get(r["src"], 4)), reverse=True)
    groups, by_day = [], {}
    for r in heads:
        d = _days(r["s"])
        hit = None
        for back in range(0, 4):
            for g in by_day.get(d + back, []):
                if g["cat"] == r["cat"] or set(g["g"].strip("|").split("|")) & set(r["g"].strip("|").split("|")):
                    daily = back == 0 and g["cat"] == r["cat"] and r["cat"] in ("Stock market", "Naira") and DAILY.search(g["c"]) and DAILY.search(r["c"]) \
                        and not (TURN.search(g["c"]) and TURN.search(r["c"]))
                    if daily or any(same_story(t, r["_t"]) for t in g["_ts"]):
                        hit = g
                        break
            if hit:
                break
        if hit:
            if any(same_story(t, r["_t"]) for t in hit["_ts"]):
                hit["_srcs"].add(r["src"])
                hit["_ts"].append(r["_t"])
            better = (r["score"] + 2 * SOURCE_PREF.get(r["src"], 4)) > (hit["score"] + 2 * SOURCE_PREF.get(hit["src"], 4))
            if better:
                for f in ("s", "e", "c", "u", "src", "cat", "g", "score"):
                    hit[f] = r[f]
            continue
        r["_ts"], r["_srcs"] = [r["_t"]], {r["src"]}
        groups.append(r)
        by_day.setdefault(d, []).append(r)
    out = []
    for g in groups:
        g["n"] = len(g["_srcs"])
        g["score"] = min(94, g["score"] + 6 * min(3, g["n"] - 1))
        if g["score"] < (min(min_score, JOBS_MIN) if g["cat"] == "Jobs" else min_score):
            continue
        for f in ("_t", "_ts", "_srcs"):
            g.pop(f, None)
        out.append(g)
    return notes + out
