"""Site only text edits to engine/app-script.js. Re-run after any new extraction of [App Script Live] from Power BI.
The figures no longer come from the corporate Excel workbook, so the source labels say where they come from now."""
import os, re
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
    # ---- news and comments (28 Dec 2026); the functions themselves are in engine/news.js
    # events carry a category, a score, how many publishers ran the story, note or headline, and the reading a note is for
    ("src:t[5]||'',r:+t[6]||99}", "src:t[5]||'',r:+t[6]||99,k:t[7]||'',w:+t[8]||50,np:+t[9]||1,nt:'h'!==t[10],hd:'p'===t[10],pin:t[11]||''}", 1),
    # category buttons above each news list
    ("'gr'===i&&((y.gr=y.gr||{})", "'nc'===i?((y.nc=y.nc||{})[a.split(':')[0]]=a.slice(a.indexOf(':')+1)):'gr'===i&&((y.gr=y.gr||{})", 1),
    ("T[n]?hn(T[n])", "0===n.indexOf('A:')?w[n.slice(2)]().replace('WHAT THE CHART SHOWS','gdGn'===n.slice(2)?'WHAT THE GROWTH CHART SHOWS':'WHAT THE ANNUAL CHART SHOWS'):T[n]?hn(T[n],n)", 1),
    # the yearly chart on each detail page had no comment: it now sits above the headlines (below its chart on mobile)
    ("['tx',t[4].slice(0,1),2,2,1,1]]):xn('1.3fr 1fr','1fr 1fr',[['ch',[t[1]],1,1,2,1]", "['tx',['A:'+t[4][1],t[4][0]],2,2,1,1]]):xn('1.3fr 1fr','1fr 1fr',[['ch',[t[1]],1,1,2,1]", 1),
    ("(t[2]?'<div class=\\'mc\\'>'+bn(t[2])+'</div>':'')+'</div>'", "(t[2]?'<div class=\\'mc\\'>'+bn(t[2])+'</div><div class=\\'tx\\'>'+bn('A:'+t[4][1])+'</div>':'')+'</div>'", 1),
    # Global page: a comment on the four charts beside the headlines
    ("['tx',['K:brent,gprod,gcons','bDD'],2,1,1,2]", "['tx',['glN'],2,1,1,1],['tx',['bDD'],2,2,1,1]", 1),
    ("xn('1fr 1fr','1.3fr .62fr 1fr',", "xn('1fr 1fr','1.2fr .92fr 1fr',", 1),
    ("npAn:function(){return J('nig',Q(),'y',{noun:'Nigerian oil production totalled',fv:function(n){return I(n,0)+' million barrels'},sv:function(n){return I(n,0)+' million barrels'},src:'NUPRC monthly production and the oil theft tracker',ev:!1}).replace('totalled rose','rose').replace('totalled fell','fell')}",
     "npAn:function(){return Ny()},glN:function(){return Nm()}", 1),
    # Local page: the monthly chart gets its own comment above the headlines
    ("['tx',['npDD'],2,2,1,1]]", "['tx',['npMn','npDD'],2,2,1,1]]", 1),
    # inflation in the comments to two decimals, as on its card
    ("inMn:function(){return J('inf',vn('inf'),'m')}", "inMn:function(){return J('inf',vn('inf'),'m',{fv:function(n){return I(n,2)+'%'}})}", 1),
    ("inAn:function(){return J('inf',pn('inf'),'y',{noun:'average headline inflation',ev:!1})}", "inAn:function(){return J('inf',pn('inf'),'y',{noun:'average headline inflation',ev:!1,fv:function(n){return I(n,2)+'%'}})}", 1),
    # and the theft chart gets the latest theft and pipeline news under its comment
    ("['tx',['K:nig','npAn'],2,1,1,1]", "['tx',['npAn','npTH'],2,1,1,1]", 1),
    ("npDD:['NigeriaProduction','OilTheft'],", "npDD:['NigeriaProduction','OilTheft'],npTH:['OilTheft'],", 1),
    # percentages written the same way everywhere, inflation to two decimals as on its card
    ("noun:'headline inflation',long:function(n){return I(n,1)+' percent'}", "noun:'headline inflation',long:function(n){return I(n,2)+'%'}", 1),
    ("return I(n,2)+' percent'", "return I(n,2)+'%'", 2),
    # plain names in the comments
    ("noun:'Nigeria external reserves'", "noun:'Nigeria\u2019s external reserves'", 1),
    ("noun:'Nigeria GDP per capita on a rolling twelve-month basis'", "noun:'Nigeria\u2019s GDP per capita over four quarters'", 1),
    ("noun:'average daily production'", "noun:'Nigeria\u2019s oil production, excluding condensates,'", 1),
    ("noun:'the official rate'", "noun:'the official naira rate'", 1),
    ("noun:'the average official rate'", "noun:'the average official naira rate'", 1),
    # date labels under the line charts: evenly spaced between the first and the last, so the end ones no longer touch the next
    ("var k=Math.round(T*(i.length-1)/Math.max(1,C-1)),G=B(k),", "var k=Math.round(T*(i.length-1)/Math.max(1,C-1));if(!E&&T&&T<C-1){var gw=.31*a*ln(i[0].d,t.per).length,g0=B(0)+gw,g1=B(i.length-1)-gw;k=Math.max(1,Math.min(i.length-2,Math.round((g0+T*(g1-g0)/(C-1)-B(0))/(B(i.length-1)-B(0))*(i.length-1))))}var G=B(k),", 1),
    # the figures come from the World Bank (SL.UEM.TOTL.ZS), not from NBS
    ("src:'National Bureau of Statistics',t1:'Unemployment Rate — Annual',s1:'National unemployment rate, %'", "src:'World Bank, modelled ILO estimate',t1:'Unemployment Rate — Annual',s1:'World Bank, modelled ILO estimate, % of the labour force'", 1),
]

# functions replaced or added from engine/news.js and engine/stories.js
NEWS = os.path.join(os.path.dirname(P), "news.js")


def span(src, name):
    """Start and end of `function name(...){...}` in src, skipping strings, templates of quotes and regular expressions."""
    i = src.index("function %s(" % name)
    j, depth, q = src.index("{", i), 0, None
    while True:
        c = src[j]
        if q:
            if c == "\\":
                j += 1
            elif c == q:
                q = None
        elif c in "'\"":
            q = c
        elif c == "/" and src[j - 1] in "(,=:[!&|?{};" and src[j + 1] not in "/*":
            q = "/"
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if not depth:
                return i, j + 1
        j += 1


s = open(P, encoding="utf-8").read()
for a, b, n in EDITS:
    if b in s:
        continue  # already applied
    c = s.count(a)
    assert c == n, (c, a[:90])
    s = s.replace(a, b)
news = open(NEWS, encoding="utf-8").read() + "\n" + open(os.path.join(os.path.dirname(P), "stories.js"), encoding="utf-8").read()
for name in re.findall(r"^function (\w+)\(", news, re.M):
    a, b = span(news, name)
    body = news[a:b]
    if "function %s(" % name in s:
        i, j = span(s, name)
        s = s[:i] + body + s[j:]
    else:
        i = s.index("function an(")
        s = s[:i] + body + "\n" + s[i:]
# Power BI needed a hidden copy of every link so that clicks opened; a web page does not
for name, body in (("Gpb", "function Gpb(){}"), ("Gk", "function Gk(){return!1}")):
    i, j = span(s, name)
    s = s[:i] + body + s[j:]
assert "corporate workbook" not in s
open(P, "w", encoding="utf-8").write(s)
print("site edits applied")
