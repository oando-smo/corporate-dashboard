/* News lists and chart comments for the Corporate Development Statistics site.
   scripts/site_edits.py puts these functions into engine/app-script.js in place of the Power BI versions of the same name,
   so edit them here and run that script. Names used from the engine:
   m series settings, v series values, p events, y screen state, t today, s mobile, N escape, I number format, _ period name,
   X event has tag, B add days, O to date, H W S dates, L rows in the chosen period, V latest value and its change, K sentence case. */

/* order of the category buttons */
function Nc() { return ['Oil price', 'OPEC+', 'Conflict and sanctions', 'Supply', 'Demand', 'Stocks', 'Forecasts', 'Oil output', 'Theft and pipelines', 'Fuel and refining', 'Naira', 'Reserves', 'Interest rates', 'Inflation', 'Growth', 'Jobs', 'Federal budget', 'Revenue sharing', 'Revenue and tax', 'Public debt', 'Power', 'Stock market', 'Oando']; }

/* the Nigerian panel on the Overview covers most categories, so its buttons are groups of them */
function Ng0() {
  return { 'Oil and gas': ['Oil output', 'Theft and pipelines', 'Fuel and refining', 'Oando'], 'Naira and reserves': ['Naira', 'Reserves'], 'Prices and rates': ['Inflation', 'Interest rates'],
    'Growth and jobs': ['Growth', 'Jobs'], 'Budget and debt': ['Federal budget', 'Revenue sharing', 'Revenue and tax', 'Public debt'], 'Power': ['Power'], 'Stock market': ['Stock market', 'Oando'] };
}

/* the events that fit a page and the chosen period, newest first */
function Np(tags) {
  return p.filter(function (n) { return !n.hd && X(n, tags) && n.s <= y.t && n.e >= y.f; })
    .sort(function (a, b) { return a.s < b.s ? 1 : a.s > b.s ? -1 : b.w - a.w; });
}

/* a news list: category buttons, then the strongest recent stories with no category crowding out the rest */
function Nl(tags, key, lim, title) {
  var all = Np(tags).filter(function (n) { return 'loc' !== y.v || 'npDD' !== key || 'Theft and pipelines' !== n.k; }),   // theft has its own list there
     cat = (y.nc || {})[key] || '', near = all.slice(0, 90), gs = 'on' === key ? Ng0() : null, fits = function (n, c) { return gs ? gs[c].indexOf(n.k) >= 0 : n.k === c; },
    cats = (gs ? Object.keys(gs) : Nc()).filter(function (c) { return near.filter(function (n) { return fits(n, c); }).length > 1; });
  if (cat && cats.indexOf(cat) < 0) cat = '';
  var rows;
  if (cat) rows = all.filter(function (n) { return fits(n, cat); }).slice(0, lim);
  else {
    var pool = near.slice(0, 60), used = {}; rows = [];
    var top = pool.length ? O(pool[0].s) : 0;
    while (rows.length < lim && pool.length) {
      var best = 0, bv = -1e9;
      pool.forEach(function (n, i) {
        var q = n.w - 2.2 * Math.min(25, (top - O(n.s)) / 864e5) - 11 * (used[n.k] || 0);
        if (q > bv) { bv = q; best = i; }
      });
      var g = pool.splice(best, 1)[0]; used[g.k] = (used[g.k] || 0) + 1; rows.push(g);
    }
    rows.sort(function (a, b) { return a.s < b.s ? 1 : a.s > b.s ? -1 : b.w - a.w; });
  }
  var bar = cats.length > 1 ? "<div class='nf'>" + [''].concat(cats).map(function (c) {
    return "<button data-a='nc' data-v='" + key + ':' + N(c) + "' class='" + (c === cat ? 'on' : '') + "'>" + (c ? N(c) : 'All') + '</button>';
  }).join('') + '</div>' : '';
  return "<div class='hh'>" + title + '</div>' + bar + (rows.length ? rows.map(function (n) {
    var h = N(K(n.c).replace(/\.$/, '')), more = n.np > 1 ? ' and ' + (n.np - 1) + (n.np > 2 ? ' others' : ' other') : '';
    var when = n.s.slice(0, 7) !== n.e.slice(0, 7) ? W(n.s) + ' to ' + W(n.e) : n.nt && n.s !== n.e ? W(n.s) : +n.s.slice(8, 10) + ' ' + W(n.s).slice(0, 3) + (n.s.slice(0, 4) !== t.slice(0, 4) ? ' ' + n.s.slice(0, 4) : '');
    return "<div class='nw'><span class='ng'>" + N(n.k) + "</span><div class='nx'>" + (n.u ? "<a href='" + N(n.u) + "' target='_blank' rel='noopener noreferrer'>" + h + '</a>' : '<b>' + h + '</b>') +
      "</div><span class='ns'><b>" + when + '</b> · ' + N(n.src) + more + '</span></div>';
  }).join('') : "<div class='bs'>No news is held for the period currently selected.</div>");
}

function hn(tags, key) {
  if ('npTH' === key) return Nl(tags, key, 6, 'LATEST ON THEFT AND PIPELINES');
  return Nl(tags, key || 'x', 'mac' === y.v ? ('fiscal' === y.m ? 13 : 8) : 8, 'LATEST HEADLINES');
}

/* Overview panels: a short summary (or the chosen comparison), then the news */
function an(n, tags, e) {
  var glob = 'brent' === e[0], top;
  if (y.cmp) { top = e.map(en).join(''); top = top && "<div class='bh'>" + y.cmp + ' CHANGE</div>' + top; }
  else { top = glob ? Ng() : Nn(); if (top) top += glob ? Sn('brent') : Sn('fx') + Sn('nig'); top = top && "<p class='nt nq'>" + top + '</p>'; }
  return "<div class='br'><div class='bt'>" + n + (y.cmp ? ' · ' + y.cmp : '') + "</div><div class='bc'>" + top + Nl(tags, glob ? 'og' : 'on', 14, 'IN THE NEWS') + '</div></div>';
}
function Nd(q) { return 'd' === m[q].fq ? H(V(q).LastD) : 'q' === m[q].fq ? _(V(q).LastD, 'q') : S(V(q).LastD); }
function Nb(q) {
  var r = V(q), o = m[q]; if (!r || null == r.dv) return '';
  var a = Math.abs(r.dv), k = { WoW: 'on a week earlier', MoM: 'on a month earlier', QoQ: 'on the quarter before', YoY: 'on a year earlier' }[r.auto];
  return a < (o.pp ? .005 : .05) ? ', unchanged ' + k : ', ' + (r.dv > 0 ? 'up ' : 'down ') + I(a, o.pp ? 2 : 1) + (o.pp ? ' percentage points ' : '% ') + k;
}
function Ng() {
  var a = V('brent'), b = V('gprod'), c = V('gcons'), x = '';
  if (a) x += 'Brent crude was $' + I(a.last.v, 2) + ' per barrel on ' + Nd('brent') + Nb('brent') + '.';
  if (b && c && b.LastD === c.LastD) {
    var d = b.last.v - c.last.v;
    x += ' World oil production was ' + I(b.last.v, 2) + ' million barrels a day in ' + Nd('gprod') + ' and consumption was ' + I(c.last.v, 2) + ' million, so production was ' +
      (Math.abs(d) < .05 ? 'in line with consumption.' : I(Math.abs(d), 2) + ' million barrels a day ' + (d > 0 ? 'above' : 'below') + ' consumption.');
  }
  return x;
}
function Nn() {
  var x = [], f = V('fx'), r = V('res'), i = V('inf'), q = V('nig'), g = V('gdpg');
  if (f) x.push('The official naira rate was ₦' + I(f.last.v, 2) + ' per dollar on ' + Nd('fx') + Nb('fx') + '.');
  if (r) x.push('External reserves were $' + I(r.last.v, 1) + ' billion on ' + H(r.LastD) + Nb('res') + '.');
  if (i) x.push('Inflation was ' + I(i.last.v, 2) + '% in ' + Nd('inf') + (g ? ' and the economy grew ' + I(g.last.v, 2) + '% in ' + Nd('gdpg') : '') + '.');
  if (q) x.push('Oil production was ' + I(q.last.v, 2) + ' million barrels a day in ' + Nd('nig') + Nb('nig') + '.');
  return x.join(' ');
}

/* ---------------------------------------------------------------- comments on the charts */
function Nk(e) {
  return { brent: ['Oil price', 'Conflict and sanctions', 'Forecasts', 'OPEC+'], gprod: ['Supply', 'OPEC+', 'Stocks', 'Forecasts'], gcons: ['Demand', 'Stocks', 'Forecasts'], ngx: ['Stock market'], nig: ['Oil output', 'Theft and pipelines'],
    res: ['Reserves'], inf: ['Inflation'], gdpc: ['Growth'], gdpg: ['Growth'], fx: ['Naira'], unemp: ['Jobs'], powG: ['Power'], faac: ['Revenue sharing'] }[e] || [];
}
/* first and last day of a reading's period */
function Nr(d, t) {
  if ('d' === t) return [d, d];
  if ('w' === t) return [d, B(d, 6)];
  if ('y' === t) return [d.slice(0, 4) + '-01-01', d.slice(0, 4) + '-12-31'];
  var a = 'q' === t ? P(d.slice(0, 8) + '01', -2).slice(0, 8) + '01' : d.slice(0, 8) + '01';
  return [a, B(P(a, 'q' === t ? 3 : 1), -1)];
}
/* the note that belongs to a high or a low: one written for it, else the closest landmark note that began in or shortly before it */
function Ne(e, d, t, tags, used) {
  var r = Nr(d, t), pin = e + '@' + ('y' === t ? d.slice(0, 4) : 'q' === t || 'm' === t ? d.slice(0, 7) : ''), hit = null, bs = 1e9;
  p.forEach(function (n) { if (n.pin && (',' + n.pin + ',').indexOf(',' + pin + ',') >= 0) hit = n; });
  if (hit) return used[hit.u + hit.c] ? null : hit;
  if ('y' === t) return null;
  p.forEach(function (n) {
    if (!n.nt || n.hd || !/brent|gprod|gcons/.test(e) && Nk(e).indexOf(n.k) < 0 || n.pin && n.pin.indexOf(e + '@') >= 0 || used[n.u + n.c] || !X(n, tags) || n.s > r[1] || n.s < B(r[0], -62)) return;
    var q = 26 * n.r + Math.abs(O(r[1]) - O(n.s)) / 864e5 / 3;
    if (q < bs) { bs = q; hit = n; }
  });
  return hit;
}
/* the ways a headline would print a figure */
function Nv(e, z) {
  return ('faac' === e ? [I(z / 1e3, 3), I(z / 1e3, 2), I(z, 1), I(z, 2)] : 'powG' === e ? [I(z, 0)] : 'gdpc' === e ? [I(z, 0)] : [I(z, 2), I(z, 1)]).filter(function (x) { return x.length > 2; });
}
/* the strongest report on a reading. Official figures come out a month or a quarter later, so those headlines are looked for
   after the period ends and, for a high or a low, are used only when they quote the figure on the chart. */
function Nh(e, d, t, tags, val, used, late) {
  var r = Nr(d, t), cs = Nk(e), hit = null, bs = 57, lag = { inf: 1, faac: 1, nig: 1, powG: 1, gdpg: 1, gdpc: 1, gprod: 1, gcons: 1 }[e], end = late || lag ? B(r[1], { m: lag ? 50 : 25, q: 100 }[t] || 0) : r[1];
  var word = { brent: /(oil|brent|crude).*(price|slip|fall|fell|rise|rose|gain|drop|surge|jump|tumbl|steady|rall|settle|\$)/i, inf: /inflation/i, gdpc: /per capita|gdp (grow|accelerat|expand|rise)|gdp.*\d\.\d+%/i, gdpg: /gdp/i, powG: /generation|grid|megawatt|mw/i,
    gcons: /demand|consum/i, gprod: /output|production|supply/i, nig: /output|production|bpd/i, res: /reserves/i, fx: /naira/i }[e];
  if ('d' === t) r[0] = B(d, -3);
  if (lag && !late) r[0] = r[1];
  if (end > y.t) end = y.t;
  p.forEach(function (n) {
    if (n.nt || used[n.u + n.c] || !X(n, tags) || n.s < r[0] || n.s > end || cs.indexOf(n.k) < 0 || word && !word.test(n.c)) return;
    var has = val && val.filter(function (z) { return z && new RegExp('(^|[^\\d.,])' + z.replace(/\./g, '\\.') + '(?![\\d]|[.,]\\d)').test(n.c); })[0];
    if (lag && !late && !has) return;
    var q = n.w - ('brent' === e ? 5 : 14) * cs.indexOf(n.k) + (has ? 40 + (new RegExp('(to|at|hits|shares?|of) [N₦$]?' + has.replace(/\./g, '\\.')).test(n.c) ? 8 : 0) : 0);
    if (q > bs) { bs = q; hit = n; hit.has = !!has; }
  });
  return hit;
}
function Nq(n) { return '“' + N(K(n.c).replace(/\.$/, '')) + '” (' + Y(n) + ')'; }
function Nw(n) { return N(n.c.replace(/[.\s]+$/, '')) + ' (' + Y(n) + ')'; }

/* a note joined to the reading it belongs to */
function Nj(n) { return (/^(after|while) /.test(n.c) ? ', ' : ', at a time when ') + Nw(n); }

/* ---------------------------------------------------------------- what was happening (facts are in engine/stories.js) */
function Sf(x) { return x[4] ? '“' + N(K(x[1]).replace(/\.$/, '')) + '” was reported on ' + H(x[0]) + ' (' + Y({ src: x[2], u: x[3] }) + ').' : N(x[1].replace(/\.$/, '')) + ' (' + Y({ src: x[2], u: x[3] }) + ').'; }
function Sm(z, d, per) { return ('d' === per ? 'on ' : 'in ') + _(z.d, per); }
/* the headlines that best tell what happened between two dates, strongest first. c is the change on the chart: a report of a rise is
   preferred while the figure rose, and of a fall while it fell. */
function Se(e, a, b, c, k) {
  var cs = Nk(e), tag = m[e].tag, r = [], days = (O(b) - O(a)) / 864e5,
    up = /\b(rise|rose|rising|gain|jump|surge|climb|rall|record|soar|boost|recover|rebound|increas|expand|accelerat|grow|grew|high)/i, dn = /\b(fall|fell|drop|slip|slid|declin|low|slump|eas|slow|cut|shrink|shrank|plunge|tumbl|loss|lose|weak)/i;
  if ('fx' === e) { up = /weaken|depreciat|fall|fell|slip|drop|pressure|slump|crash|los|low/i; dn = /gain|strengthen|appreciat|firm|rise|rose|rally|high/i; }
  var word = { brent: /(oil|brent|crude)\b.*(price|slip|fall|fell|drop|rise|rose|gain|surge|jump|climb|tumbl|slump|settle|rall|snap|dip|\$\d)|prices.*(oil|crude)/i, inf: /inflation/i, gdpc: /(gdp|econom).*(gr[eo]w|accelerat|expand|shr[ai]nk|contract|recession|\d%)|recession/i,
    gdpg: /(gdp|econom).*(gr[eo]w|accelerat|expand|shr[ai]nk|contract|recession)|recession/i, powG: /^(?!.*(mini-?grid|licen|permit|recover|revenue|billion|meter)).*(generation|grid|megawatt|\bmw\b|blackout|outage|gas supply|vandal)/i, faac: /(faac|federation|states).*(shar|distribut|disburs|revenue)|(shar|distribut|disburs).*(faac|states)/i,
    ngx: /all-share|\basi\b|stock market|equit|seplat|aradel|oando|(oil|energy).*(stock|shares|index)/i, res: /reserves/i, fx: /naira/i, nig: /output|production|bpd|barrels|pipeline/i, gcons: /^(?!.*production).*(demand|consum)/i, gprod: /^(?!.*(brent|price)).*(output|production|supply)/i }[e],
    not = /\?|\b(could|may|might|should|will|opinion|analysis|explainer|how|why|what|top \d+|projects?|projected|predicts?|sees|expects?|targets? (?!.*(raise|cut))|recipient|tops state|omits)\b|\bto (surge|hit|grow|reach|rise|fall)\b.*\b20\d\d\b/i;
  p.forEach(function (n) {
    if (n.nt || n.s < a || n.s > b || n.w < 58 || cs.indexOf(n.k) < 0 || !X(n, [tag]) || word && !word.test(n.c) || not.test(n.c) || /[A-Z]{4,} [A-Z]{4,} [A-Z]{2,}|^\[|\b[A-Z]-[A-Z]-[A-Z]|!|^[A-Z ]{8,}:|^All hail|Reserves 20\d\d$/.test(n.c)) return;
    var q = n.w - ('brent' === e ? 2 : 5) * cs.indexOf(n.k) + 3 * Math.min(4, n.np) + (/\b(as|after|amid|due|because|over|following)\b/i.test(n.c) ? 12 : 0), u = up.test(n.c), d = dn.test(n.c);
    if (c && u !== d) q += u === c > 0 ? 12 : -30;
    r.push([q, n]);
  });
  r.sort(function (i, j) { return j[0] - i[0]; });
  var out = [];
  r.forEach(function (x) { if (out.length < k && !out.some(function (z) { return Math.abs(O(z[0]) - O(x[1].s)) / 864e5 < Math.min(25, days / 4); })) out.push([x[1].s, x[1].c, x[1].src, x[1].u, 1]); });
  return out;
}
/* the phases in engine/stories.js, carried on by the site itself: after the last written fact the figures are split at each turning
   point, and every new stretch takes its events from the news archive, so nothing has to be typed in for a new month */
function Sx(e) {
  if (Sx.p !== p) { Sx.p = p; Sx.r = {}; }
  if (Sx.r[e]) return Sx.r[e];
  var hand = Sp()[e] || [], out = Sx.r[e] = hand.map(function (h) { return h.slice(); }), last = out[out.length - 1], o = m[e], l0 = '', mm = [], th = { brent: 8, gprod: 2, gcons: 2, ngx: 10, nig: 7, res: 5, inf: 1, gdpc: 8, gdpg: .6, fx: 4, powG: 7, faac: 15 }[e];
  if (!last || !th) return out;
  out.forEach(function (h) { h[3].forEach(function (x) { if (x[0] > l0) l0 = x[0]; }); });
  (v[e] || []).forEach(function (z) {   // one value a month: the average, or the last one for reserves
    var k = z.d.slice(0, 7), c = mm[mm.length - 1];
    if (k < last[0]) return;
    if (!c || c.d !== k) mm.push({ d: k, s: z.v, n: 1 }); else if ('res' === e) c.s = z.v; else { c.s += z.v; c.n++; }
  });
  if (mm.length < 2) return out;
  mm.forEach(function (z) { z.v = z.s / z.n; });
  var by = function (a, b) { return o.pp ? b.v - a.v : (b.v - a.v) / Math.abs(a.v) * 100; }, hi = 0, lo = 0, dir = 0, cuts = [];
  mm.forEach(function (z, i) {
    if (dir >= 0) { if (z.v > mm[hi].v) hi = i; else if (by(mm[hi], z) <= -th) { if (hi) cuts.push(hi); dir = -1; lo = i; return; } }
    if (dir <= 0) { if (z.v < mm[lo].v) lo = i; else if (by(mm[lo], z) >= th) { if (lo) cuts.push(lo); dir = 1; hi = i; } }
  });
  cuts = cuts.filter(function (i) { return mm[i].d >= l0.slice(0, 7); });
  var from = B(l0, 1), end = function (i) { return B(P(mm[i].d + '-01', 1), -1); }, start = 0;
  cuts.concat([mm.length - 1]).forEach(function (i, q) {
    var c = by(mm[start], mm[i]), b = q === cuts.length ? '9999-12-31' : end(i), a = q ? B(end(start), 1) : from;
    if (!q) { last[3] = last[3].concat(a < b ? Se(e, a, b, c, 4) : []); if (cuts.length) last[1] = mm[i].d; }
    else { var x = Se(e, a, b, c, 4); if (x.length) out.push([mm[start].d, q === cuts.length ? '' : mm[i].d, 6, x]); }
    start = i;
  });
  return out;
}
/* the phases of a series that fall in the chosen dates, oldest first, each with the change on the chart and what was happening */
function Sw(e, n, per, f, max) {
  var u = (J2.u = J2.u || {})[e] = {}, all = Sx(e), o = m[e], rows = [], seen = {};
  if (!n.length) return '';
  all.forEach(function (h) {
    var a = h[0] + '-01', b = h[1] ? B(P(h[1] + '-01', 1), -1) : '9999-12-31', z = n.filter(function (q) { var r = Nr(q.d, per); return r[1] >= a && r[0] <= b && ('q' !== per || r[1] <= b || '9999-12-31' === b); }),
      x = h[3].filter(function (q) { return q[0] >= y.f && q[0] <= y.t && !seen[q[1]]; });
    if (!z.length || !x.length) return;
    x.forEach(function (q) { seen[q[1]] = 1; });
    rows.push({ w: h[2], z: z, x: x, a: a });
  });
  if (!rows.length && (O(y.t) - O(y.f)) / 864e5 > 100) {   // no written fact inside the dates: the strongest headlines inside them
    var hs = Se(e, y.f, y.t, n[n.length - 1].v - n[0].v, 3);
    if (hs.length) rows = [{ w: 1, z: n, x: hs, a: y.f }];
  }
  if (!rows.length) all.forEach(function (h) {   // else the last thing that happened in the year before them, in the same phase
    var a = h[0] + '-01', b = h[1] ? B(P(h[1] + '-01', 1), -1) : '9999-12-31', x = h[3].filter(function (q) { return q[0] <= y.t && q[0] >= P(y.f, -12); }).sort(function (i, j) { return i[0] < j[0] ? 1 : -1; });
    if (x.length && a <= y.t && b >= y.f) rows = [{ w: 1, z: n, x: x.slice(0, 1), a: a }];
  });
  rows.sort(function (i, j) { return j.w - i.w; });
  rows = rows.slice(0, max || 6).sort(function (i, j) { return i.a < j.a ? -1 : 1; });
  var each = max ? 1 : { 1: 4, 2: 3, 3: 2 }[rows.length] || 1;
  return rows.map(function (h) {
    var x = h.x.slice(0, each).sort(function (i, j) { return i[0] < j[0] ? -1 : 1; }), z = h.z, i = z[0], j = z[z.length - 1], t = '';
    x.forEach(function (q) { u[q[1]] = 1; });
    if (z.length > 1 && (z.length < n.length || max)) {
      var c = o.pp ? j.v - i.v : (j.v - i.v) / Math.abs(i.v) * 100, lo = i.v, hi = i.v, name = { brent: 'Brent', gprod: 'World production', gcons: 'World consumption', ngx: 'The index', nig: 'Output', res: 'Reserves', inf: 'Inflation', gdpc: 'GDP per person', gdpg: 'Growth', fx: 'The naira', powG: 'Generation', faac: 'The amount shared' }[e] || 'The figure';
      z.forEach(function (q) { lo = Math.min(lo, q.v); hi = Math.max(hi, q.v); });
      t = Math.abs(c) < (o.pp ? .3 : 'fx' === e ? 1 : 2) ? ('fx' === e ? 'The official rate' : name) + ' was between ' + f(lo) + ' and ' + f(hi) + ' from ' + _(i.d, per) + ' to ' + _(j.d, per) + '. '
        : name + ' ' + ('fx' === e ? c > 0 ? 'weakened' : 'strengthened' : c > 0 ? 'rose' : 'fell') + ' from ' + f(i.v) + ' ' + Sm(i, 0, per) + ' to ' + f(j.v) + ' ' + Sm(j, 0, per) + '. ';
    }
    return "<p class='nt'>" + t + x.map(Sf).join(' ') + '</p>';
  }).join('');
}
/* the years with the largest changes, oldest first, and what happened in them */
function Sa(e, n, f, skip) {
  var u = (J2.u || {})[e] || {}, o = m[e], ph = Sx(e), rows = [];
  if (J2.u) delete J2.u[e];
  n.forEach(function (z, i) {
    var q = z.d.slice(0, 4), h = Sy(e, q);
    if (!i || 1 === i && skip || q === y.t.slice(0, 4) && q !== t.slice(0, 4) && y.t.slice(5) < '12-01' && 'unemp' !== e) return;
    if (h) h = [q, h[0], h[1], h[2]];
    else ph.forEach(function (p) { p[3].forEach(function (x) { if (!h && x[0].slice(0, 4) === q && x[0] <= y.t && !u[x[1]]) h = x; }); });
    if (!h && Nk(e).length) h = Se(e, q + '-01-01', q + '-12-31' < y.t ? q + '-12-31' : y.t, z.v - n[i - 1].v, 1)[0];
    if (h) rows.push({ z: z, h: h, c: o.pp ? z.v - n[i - 1].v : (z.v - n[i - 1].v) / Math.abs(n[i - 1].v) * 100, last: i === n.length - 1 });
  });
  rows.sort(function (i, j) { return j.last - i.last || Math.abs(j.c) - Math.abs(i.c); });
  return rows.slice(0, 5).sort(function (i, j) { return i.z.d < j.z.d ? -1 : 1; }).map(function (r) {
    var q = r.z.d.slice(0, 4), a = Math.abs(r.c), now = q === t.slice(0, 4) && 'unemp' !== e, w = 'fx' === e ? r.c > 0 ? 'weakened' : 'strengthened' : r.c > 0 ? 'rose' : 'fell';
    return "<p class='nt'>In " + q + (now ? ' so far' : '') + ' the ' + ('unemp' === e ? 'rate ' : 'nig' === e ? 'total ' : 'fx' === e ? 'naira ' : 'average ') + (a < (o.pp ? .05 : .5) ? 'was little changed at ' : (now ? "has " + ({ rose: "risen", fell: "fallen" }[w] || w) : w) + ' by ' + I(a, o.pp ? 2 : 1) + (o.pp ? ' percentage points to ' : '% to ')) + f(r.z.v) + '. ' + Sf(r.h) + '</p>';
  }).join('');
}
/* headlines carried inside a short choice of dates */
function Sh(e, tags, used) {
  if ((O(y.t) - O(y.f)) / 864e5 > 100) return '';
  var cs = Nk(e), r = [], k = {};
  p.filter(function (n) { return !n.nt && !used[n.u + n.c] && X(n, tags) && n.s >= y.f && n.s <= y.t && cs.indexOf(n.k) >= 0 && n.w >= 60; })
    .sort(function (a, b) { return b.w - 6 * cs.indexOf(b.k) - (a.w - 6 * cs.indexOf(a.k)); })
    .forEach(function (n) { var d = n.s.slice(0, 9); if (r.length < 3 && !k[d]) { k[d] = 1; r.push(n); used[n.u + n.c] = 1; } });
  r.sort(function (a, b) { return a.s < b.s ? -1 : 1; });
  return r.length ? "<p class='nt'>News in these dates included " + r.map(function (n) { return Nq(n) + ' on ' + H(n.s).replace(/ \d+$/, ''); }).join(r.length > 2 ? ', ' : ' and ').replace(/, (?=(?:(?!, “).)*$)(?=“)/, ' and ') + '.</p>' : '';
}
/* the most recent situation, for the Overview panels */
function Sn(e) {
  var h = Sx(e).map(function (p) { return p[3].filter(function (x) { return x[0] >= y.f && x[0] <= y.t; }); }).filter(function (x) { return x.length; }), x = h.length && h[h.length - 1][0], from = B(y.t, -45);
  if ((!x || x[0] < from) && 'nig' !== e) x = Se(e, from < y.f ? y.f : from, y.t, 0, 1)[0] || x;
  return x ? ' ' + Sf(x) : '';
}

function J2(e, n, t0, a) {
  a = a || {};
  var o = m[e], per = t0 || 'm', tags = a.tags || [o.tag], i = n.length, head = "<div class='hh'>WHAT THE CHART SHOWS</div>";
  if (!i) return head + "<p class='nt'>There is no data in the period currently selected.</p>";
  var f0 = a.fv || o.long, f = function (z) { return f0(z).replace(' percent', '%'); }, g = a.sv || f, c = n[i - 1], l = n[0], pv = n[i - 2], hi = l, lo = l, used = {};
  n.forEach(function (z) { if (z.v > hi.v) hi = z; if (z.v < lo.v) lo = z; });
  var many = { y: 'years', q: 'quarters', m: 'months', w: 'weeks', d: 'trading days' }[per];
  var open = 'm' === per && 'd' === o.fq && c.d.slice(0, 7) === t.slice(0, 7) || 'm' === per && 'res' === e && c.d.slice(0, 7) === t.slice(0, 7) || 'y' === per && c.d.slice(0, 4) === t.slice(0, 4) && 'unemp' !== e;
  var at = function (z) {
    var w = '', q = z.d.slice(0, 4);   // a year cut short by the chosen dates says so
    if ('y' === per && 'unemp' !== e) w = q === y.f.slice(0, 4) && y.f.slice(5) > '01-31' && v[e][0].d < y.f ? ' (from ' + S(y.f).replace(/ \d+$/, '') + ')' : q === y.t.slice(0, 4) && q !== t.slice(0, 4) && y.t.slice(5) < '12-01' ? ' (to ' + S(y.t).replace(/ \d+$/, '') + ')' : '';
    return ('d' === per ? 'on ' : 'in ') + _(z.d, per) + w;
  };
  var by = function (from, to) { return o.pp ? to - from : (to - from) / Math.abs(from) * 100; };
  var am = function (z) { return I(Math.abs(z), o.pp ? 2 : 1) + (o.pp ? ' percentage points' : '%'); };
  var noun = a.noun || o.noun, verb = 'y' === per ? (/average/.test(noun) ? 'was' : 'averaged') : 'avg' === o.agg && 'd' !== per ? 'averaged' : 'last' === o.agg ? 'stood at' : 'was';
  var they = /reserves/.test(noun), it = they ? 'they' : 'it';
  if ('unemp' === e || they && 'was' === verb) verb = they ? 'were' : 'was';
  var cut = y.f.slice(5) > '01-31' && v[e][0].d < y.f, sw = 'y' === per ? i > 1 ? Sa(e, n, g, cut) : '' : Sw(e, n, per, g), sh = '';
  var su = (J2.u || {})[e] || {}; p.forEach(function (z) { if (su[z.c]) used[z.u + z.c] = 1; });
  var A = N(noun.charAt(0).toUpperCase() + noun.slice(1)) + ' ' + (!open ? verb + ' ' + f(c.v) + ' ' + at(c) : 'last' === o.agg && 'y' !== per ? verb + ' ' + f(c.v) + ' at the latest reading of ' + _(c.d, per)
    : (they ? 'have ' : 'has ') + ('averaged' === verb ? 'averaged ' : 'been ') + f(c.v) + ' so far ' + at(c));
  if (pv) {
    var C = by(pv.v, c.v), flat = Math.abs(C) < (o.pp ? .005 : .05);
    A += ', ' + (flat ? 'level with ' : (C > 0 ? 'up ' : 'down ') + am(C) + ' from ') + g(pv.v) + ' ' + at(pv) + (flat || 'fx' !== e ? '' : C > 0 ? ', which is a weaker naira' : ', which is a stronger naira');
  }
  A += '.';
  if (i > 2) {
    var D = by(l.v, c.v);
    A += ' Over the ' + I(i, 0) + ' ' + many + ' shown ' + it + ' ' + (Math.abs(D) < .05 ? (they ? 'are' : 'is') + ' little changed from ' : (D > 0 ? 'rose ' : 'fell ') + am(D) + ' from ') + g(l.v) + ' ' + at(l) + '.';
    [[hi, 'highest'], [lo, 'lowest']].forEach(function (z) {
      var x = z[0];
      if (x === c) { A += ' The latest reading is the ' + z[1] + ' of the period.'; return; }
      A += x === l ? ' The opening reading was also the ' + z[1] : ' The ' + z[1] + ' reading was ' + g(x.v) + ' ' + at(x);
      if (sw || !1 === a.ev && 'y' !== per) { A += '.'; return; }
      var ev = Ne(e, x.d, per, tags, used), h = ev || 'y' === per ? null : Nh(e, x.d, per, tags, Nv(e, x.v), used);
      if (ev) { used[ev.u + ev.c] = 1; A += Nj(ev) + '.'; }
      else if (h) { used[h.u + h.c] = 1; A += ', when the news included ' + Nq(h) + '.'; }
      else A += '.';
    });
  }
  if ('y' !== per && !1 !== a.ev) sh = Sh(e, tags, used);
  if ('y' !== per && !1 !== a.ev && !sh) {
    var r = Nh(e, c.d, per, tags, Nv(e, c.v), used, 1);
    if (r && (r.has || !sw || /brent|res|fx/.test(e))) A += (r.has ? ' The latest figure was reported as ' : ' News around the latest reading included ') + Nq(r) + '.';
  }
  var ft = (a.src || o.src) + ' · ' + ('y' === per ? l.d.slice(0, 4) + ' to ' + c.d.slice(0, 4) : 'q' === per ? R(l.d) + ' to ' + R(c.d) : 'm' === per ? W(l.d) + ' to ' + W(c.d) : H(l.d) + ' to ' + H(c.d)) + ' · ' + I(i, 0) + ' ' + ({ y: 'annual', q: 'quarterly', w: 'weekly', d: 'daily' }[per] || 'monthly') + ' readings';
  return head + "<p class='nt'>" + A + '</p>' + sw + sh + "<div class='ft'>" + N(ft) + '</div>';
}

/* Nigeria oil output by year. The current year is part complete, so it is set against the same months of the year before,
   and the highest and lowest years are taken from complete years only. */
function Ny() {
  var q = Q(), full = q.filter(function (z) { return 12 === z.n; }), c = q[q.length - 1], head = "<div class='hh'>WHAT THE CHART SHOWS</div>", A = '', used = {};
  if (!c) return head + "<p class='nt'>There is no data in the period currently selected.</p>";
  var yr = c.d.slice(0, 4), mm = {}, a = 0, b = 0, k = 0;
  (v.nig || []).forEach(function (z) { mm[z.d.slice(0, 7)] = z.v; });
  var dim = function (z) { return new Date(Date.UTC(+z.slice(0, 4), +z.slice(5, 7), 0)).getUTCDate(); };
  if (c.n < 12) {
    L(v.nig).forEach(function (z) {
      if (z.d.slice(0, 4) !== yr) return;
      var w = (+yr - 1) + z.d.slice(4, 7);
      if (null != mm[w]) { a += z.v * dim(z.d); b += mm[w] * dim(w); k++; }
    });
    var last = _(L(v.nig).slice(-1)[0].d, 'm');
    A += 'Nigeria produced ' + I(c.v, 0) + ' million barrels of oil from ' + _(L(v.nig).filter(function (z) { return z.d.slice(0, 4) === yr; })[0].d, 'm').replace(/ \d+$/, '') + ' to ' + last + '.';
    if (k) { var C = (a - b) / b * 100; A += ' That is ' + (Math.abs(C) < .05 ? 'level with' : I(Math.abs(C), 1) + '% ' + (C > 0 ? 'more' : 'less') + ' than') + ' the ' + I(b, 0) + ' million barrels of the same months of ' + (+yr - 1) + '.'; }
  }
  var sa = Sa('nig', full, function (z) { return I(z, 0) + ' million barrels'; }, y.f.slice(5) > '01-31');
  if (full.length) {
    var z = full[full.length - 1], w = full[full.length - 2], hi = z, lo = z;
    full.forEach(function (x) { if (x.v > hi.v) hi = x; if (x.v < lo.v) lo = x; });
    A += (A ? ' The last complete year, ' : 'In ') + z.d.slice(0, 4) + (A ? ', reached ' : ' Nigeria produced ') + I(z.v, 0) + ' million barrels' + (w ? ', ' + (z.v >= w.v ? 'up ' : 'down ') + I(Math.abs(z.v - w.v) / w.v * 100, 1) + '% on ' + w.d.slice(0, 4) : '') + '.';
    if (full.length > 2) [[hi, 'highest'], [lo, 'lowest']].forEach(function (x) {
      if (x[0] === z) { A += ' It is the ' + x[1] + ' complete year shown.'; return; }
      var ev = sa ? null : Ne('nig', x[0].d, 'y', ['NigeriaProduction'], used); if (ev) used[ev.u + ev.c] = 1;
      A += ' The ' + x[1] + ' was ' + I(x[0].v, 0) + ' million barrels in ' + x[0].d.slice(0, 4) + (ev ? Nj(ev) : '') + '.';
    });
  }
  var th = L(v.theft || []);
  if (th.length) {
    var u = th[th.length - 1], g = th[th.length - 2], top = u; th.forEach(function (x) { if (x.v > top.v) top = x; });
    var td = function (z) { return I(z, z < 10 ? 2 : 1); };
    A += ' Crude oil theft and losses were ' + td(u.v) + ' million barrels in ' + u.d.slice(0, 4) + (g ? ', against ' + td(g.v) + ' million in ' + g.d.slice(0, 4) : '') + (top !== u && top !== g ? ' and a high of ' + I(top.v, 0) + ' million in ' + top.d.slice(0, 4) : '') + '.';
  }
  return head + "<p class='nt'>" + A + '</p>' + sa + "<div class='ft'>" + N('NUPRC monthly production and yearly theft figures · ' + q[0].d.slice(0, 4) + ' to ' + yr + ' · ' + q.length + ' years') + '</div>';
}

/* Global page: price, supply and demand read together */
function Nm() {
  var x = Ng(), q = pn('brent'), c = q[q.length - 1], w = q[q.length - 2], gp = L(v.gprod || []), gc = L(v.gcons || []), used = {};
  if (!x) return "<div class='hh'>WHAT THE CHARTS SHOW</div><p class='nt'>There is no data in the period currently selected.</p>";
  if (c && w) x += ' Brent has averaged $' + I(c.v, 2) + ' in ' + c.d.slice(0, 4) + (c.d.slice(0, 4) === t.slice(0, 4) ? ' so far' : '') + ', against $' + I(w.v, 2) + ' in ' + w.d.slice(0, 4) + '.';
  if (gp.length > 2) {
    var lo = gp[0]; gp.forEach(function (z) { if (z.v < lo.v) lo = z; });
    if (lo !== gp[gp.length - 1]) {
      var ev = Ne('gprod', lo.d, 'm', ['GlobalProduction'], used), cm = gc.filter(function (z) { return z.d === lo.d; })[0];
      x += ' World production was lowest in ' + S(lo.d) + ' at ' + I(lo.v, 2) + ' million barrels a day' + (cm && cm.v > lo.v ? ', which was ' + I(cm.v - lo.v, 2) + ' million below consumption' : '') + (ev ? Nj(ev) : '') + '.';
    }
  }
  return "<div class='hh'>WHAT THE CHARTS SHOW</div><p class='nt'>" + x + '</p>' + Sw('brent', U('brent'), 'm', function (z) { return '$' + I(z, 2); }, 3) + "<div class='ft'>" + N('Yahoo Finance, Brent Crude (BZ=F) front-month futures · EIA Short-Term Energy Outlook, world totals') + '</div>';
}
