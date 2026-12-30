# Corporate Development Statistics (Oando SMO)

Live site: https://oando-smo.github.io/corporate-dashboard/

The site is the CORPORATE Power BI dashboard (measures `HTML Master - Desktop` and `HTML Master - Mobile`) running natively on GitHub Pages.

* `engine/app-script.js` and `engine/app.css` are the measures `[App Script Live]`, `[App CSS]` and `[App CSS 2]`, taken from the model on 20 Dec 2026. `scripts/site_edits.py` then applies every site only change.
* `app.html` draws the page with `data/series.txt` and `data/events.txt`, which have the same format as `[App Data - Series]` and `[App Data - Events]`. It checks for new figures every minute and redraws in place.
* `index.html` is the shell (Desktop and Mobile switch, refresh button, site update check). `desktop.html` and `mobile.html` force a view. `?view=desktop|mobile` also forces a view.
* `scripts/build_data.py` rebuilds the data from web sources only. No Excel workbook is read. See the top of that file for every source.
* `data/seed` holds the series that have no live feed with full history (GDP growth, GDP per capita inputs, oil theft, power, FAAC). New periods are added to them automatically from NBS, NERC and the Federal Ministry of Information.
* `data/events/archive.json` is the permanent news archive; new headlines are added and nothing ages out. `data/events/notes.json` holds the written notes for turning points, each with its source; `pin` names the reading a note belongs to, for example `brent@2026-10`.
* `scripts/news_rules.py` decides what each headline is about, its category, its score and which headlines are the same story. The news sites are listed in `FEEDS` in `scripts/build_data.py`; add a site there.
* `engine/news.js` holds the news lists and the chart comments. After editing it, run `python3 scripts/site_edits.py`, which puts it into `engine/app-script.js`.
* `engine/stories.js` holds written facts about what was happening behind each chart, by dated phase, each with its source. The chart comments show the facts whose dates fall inside the selected range. Nothing has to be added for new months: after the last written fact, `Sx()` in `engine/news.js` splits the figures at each turning point and takes the events from the news archive. Dates with no written fact take their events from the archive too. Written facts can still be added there; run `python3 scripts/site_edits.py` afterwards.
* `.github/workflows/refresh.yml` runs `scripts/loop.sh`, which refreshes every 30 minutes and restarts itself.
