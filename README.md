# Corporate Development Statistics (Oando SMO)

Live site: https://oando-smo.github.io/corporate-dashboard/

The site is the CORPORATE Power BI dashboard (measures `HTML Master - Desktop` and `HTML Master - Mobile`) running natively on GitHub Pages.

* `engine/app-script.js` and `engine/app.css` are the measures `[App Script Live]`, `[App CSS]` and `[App CSS 2]`, taken unchanged from the model on 20 Dec 2026. `scripts/site_edits.py` then corrects the source labels that named the corporate Excel workbook.
* `app.html` draws the page with `data/series.txt` and `data/events.txt`, which have the same format as `[App Data - Series]` and `[App Data - Events]`. It checks for new figures every minute and redraws in place.
* `index.html` is the shell (Desktop and Mobile switch, refresh button, site update check). `desktop.html` and `mobile.html` force a view. `?view=desktop|mobile` also forces a view.
* `scripts/build_data.py` rebuilds the data from web sources only. No Excel workbook is read. See the top of that file for every source.
* `data/seed` holds the series that have no live feed with full history (GDP growth, GDP per capita inputs, oil theft, power, FAAC). New periods are added to them automatically from NBS, NERC and the Federal Ministry of Information.
* `data/events/archive.json` is the permanent news archive; new headlines are added and nothing ages out.
* `.github/workflows/refresh.yml` runs `scripts/loop.sh`, which refreshes every 30 minutes and restarts itself.
