"""Site only text edits to engine/app-script.js. Re-run after any new extraction of [App Script Live] from Power BI.
The figures no longer come from the corporate Excel workbook, so the source labels say where they come from now."""
import os, sys
P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine", "app-script.js")
EDITS = [
    ("src:'OPEC via the corporate workbook'", "src:'EIA Short-Term Energy Outlook, world totals'", 2),
    ("sub:'OPEC'", "sub:'EIA STEO'", 2),
    ("'OPEC · average daily production, mmbpd'", "'EIA STEO · average daily production, mmbpd'", 2),
    ("'OPEC · average daily consumption, mmbpd'", "'EIA STEO · average daily consumption, mmbpd'", 2),
    ("src:'NERC via the corporate workbook'", "src:'NERC Operational Performance Factsheets'", 1),
    ("src:'FAAC communiqués (OAGF, Ministry of Finance) via the corporate workbook'", "src:'FAAC communiqués, Federal Ministry of Information'", 1),
    # Desktop page widens with the screen (the shell keeps it between 16:10 and 21:9): the text size follows the frame
    # height as on the 1280 x 720 Power BI page, and the page is as many units wide as the frame allows, so cards and
    # charts redraw wider instead of the text growing. window.__cdxH (set in app.html) is the page height in app units:
    # 720 is the Power BI size; a larger value draws everything smaller so more fits. Mobile is unchanged.
    ("function Dn(){var n=(l.innerWidth||c)/c;o.style.zoom=n,o.style.height=(l.innerHeight||u*n)/n+'px',",
     "function Dn(){var q=l.__cdxH||u,n=s?(l.innerWidth||c)/c:Math.min((l.innerWidth||c)/(c*q/u),(l.innerHeight||q)/q);o.style.zoom=n,s||(o.style.width=Math.max(c,(l.innerWidth||c*n)/n)+'px'),o.style.height=(l.innerHeight||u*n)/n+'px',", 1),
]
s = open(P, encoding="utf-8").read()
for a, b, n in EDITS:
    c = s.count(a)
    if c == 0 and s.count(b) >= n:
        continue  # already applied
    assert c == n, (a, c)
    s = s.replace(a, b)
assert "corporate workbook" not in s
open(P, "w", encoding="utf-8").write(s)
print("site edits applied")
