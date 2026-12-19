# Tiệm Nhà Juney — website

Static website recreated from the Canva design **"Website Juney"**: the homepage with its menu and
search states (pages 1–5), one page per category with filters, sorting and pages (pages 6–9) and one
page per product (page 10). Fixed texts and pictures live in CSV files; products and their photos
come from Google Drive (one Google Sheet per category plus the photos), so the shop can add and edit
products without touching GitHub.

| Environment | Where | When |
|---|---|---|
| **Dev** | GitHub Pages — `https://<user>.github.io/<repo>/` | every push to `main`, and hourly when Drive changed (`deploy-dev-github-pages.yml`) |
| **Prod** | Cloudflare Pages | not active yet; manual run only (`deploy-prod-cloudflare.yml`) |

```
content/          ← the CSV files the shop owner edits (guide: HUONG-DAN-NOI-DUNG.md)
content/items/    ← product lists written by sync.py from the Google Sheets (don't edit by hand)
images/           ← photos, logo, social icons referenced from the CSVs
static/           ← code assets: css/, js/, icons/ (UI icons, "Đã bán" seal), fonts/, _headers
templates/        ← Jinja2: _base/_header/_macros + index, category, product
sync.py           ← reads the Sheets and photos from Google Drive (service account, read-only)
build.py          ← validates everything and renders the site into dist/
.github/workflows/      ← deploy-dev-github-pages.yml, deploy-prod-cloudflare.yml
```

## Run it locally

```bash
pip install -r requirements.txt
export GOOGLE_SERVICE_ACCOUNT_KEY="$(cat key.json)"   # optional: only to pull products from Drive
python sync.py                 # products -> content/items/, photos -> .cache/photos/
python build.py --serve        # builds into dist/ and serves http://localhost:8000
```

Without `sync.py` the site still builds from the committed `content/items/*.csv`, just without
product photos (grey placeholders).

If a CSV has a mistake (missing column, picture not found, unknown category, file not saved as UTF-8),
`build.py` prints what to fix and exits non-zero, so the GitHub Action fails and nothing broken goes live.

## Dev: GitHub Pages (active)

One-time: in the repo, open *Settings → Pages → Build and deployment → Source* and choose
**GitHub Actions**. After that, every push to `main` publishes the site within a minute or two.
The address is shown on the Pages settings screen and on each successful run of the workflow.
Pull requests only run the build, to catch CSV mistakes before they are merged.

GitHub Pages is free for public repositories. On a private repo it needs a paid GitHub plan, and the
published site is public in both cases.

## Prod: Cloudflare Pages (later)

`deploy-prod-cloudflare.yml` is ready but only runs when started by hand (*Actions → Prod – deploy to
Cloudflare Pages → Run workflow*). When you switch it on, choose its trigger, for example tags `v*`
for releases. Setup:

1. **Create the Cloudflare Pages project.** In the Cloudflare dashboard: *Workers & Pages → Create →
   Pages → Use direct upload*, name it `juney`, upload any file once. Or from a terminal:
   `npx wrangler pages project create juney --production-branch=main`.
2. **Create an API token.** In *My Profile → API Tokens → Create Token → Custom token*, give it
   **Account → Cloudflare Pages → Edit**.
3. **Add the GitHub secrets.** In the repo, open *Settings → Secrets and variables → Actions*:
   - Secrets: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` (shown on the dashboard's Workers & Pages overview).
   - Optional variable: `CLOUDFLARE_PROJECT_NAME` (defaults to `juney`).
4. Run the workflow. The site appears at `https://juney.pages.dev`. Add your own domain under the
   project's *Custom domains* tab.

## Products from Google Drive

```
juney_website/Categories/
  Ring/      "Ring – sản phẩm" (Google Sheet)  +  RING_0001_01.jpg, RING_0001_02.jpg, …
  Bracelet/  "Bracelet – sản phẩm"             +  BCL_0001_01.jpg, …
  Necklace/  "Necklace – sản phẩm"             +  NKL_…
  Pendant/   "Pendant – sản phẩm"              +  PDT_…
```

- **Mapping** lives in `content/categories.csv`: Drive folder → code prefix → page address (`nhan/`,
  `vong-tay/`, …), banner title and text, and the label of the frame/material filter.
- **Sheets:** tab *Sản phẩm*, one row per product; headers are matched without accents/case. Rows
  with status *Ẩn* (hidden) and the internal-notes column are **never** written to the repo (it is
  public). `sync.py` checks codes (prefix, 4 digits, unique across all sheets), status, required
  fields and prices; any mistake stops the sync with a Vietnamese message in the job summary and
  nothing changes, so the site keeps its last good version.
- **Photos:** file names start with the product code (case doesn't matter); the number after it
  is the order on the product page. Only new or edited files are downloaded (Drive md5 checksum),
  converted to WebP at 600 px (cards, thumbnails) and 1000 px (product photo), and kept between
  runs in the GitHub Actions cache under `.cache/photos` (not in git). Old cache entries are deleted.
- **Schedule:** the dev workflow runs hourly at :23. If the Sheets or photos changed it commits the
  new `content/items/*.csv` ("Cập nhật sản phẩm từ Google Sheets"), builds and publishes; if not, it
  stops before building. *Actions → Dev → Run workflow* publishes immediately.
- **If the Sheets can't be read** (sheet mistake, permission), the run still builds from the last good
  product list, and a separate `report` job turns the run red so it gets noticed.

Google setup (done): a service account with the Drive API and Sheets API enabled, the
`juney_website` folder shared with it as *Viewer*, and its JSON key stored as the Actions secret
`GOOGLE_SERVICE_ACCOUNT_KEY`. The key must never be committed.

## Category and product pages

- `/<slug>/` per category: banner, toolbar (filter, sort, 2/3/4 per row), filter sidebar built from
  the values present in the sheet (stone, colour, frame/material, and "Dành cho" when it varies),
  9 products per page at 3 per row. All products are in the HTML with lazy-loaded images; filtering,
  sorting and paging happen in the browser and are kept in the address (`?da=aquamarine&trang=2`),
  so a filtered page can be shared and the back button returns to it.
- `/san-pham/<code>/` per product: photo gallery, kicker (category + frame), prices, order button
  (`order_link` in `site.csv`), three folding sections (description + specs, shipping, returns; their
  texts are in `site.csv`), four related products, and schema.org Product data for Google.
- Sold products show the "Đã bán" seal (`static/icons/sold-overlay.svg`) and sort after available
  ones; the order button becomes "Đã bán".
- The homepage uses real products when there are any: *Sản phẩm mới* shows rows marked
  *Sản phẩm mới = Có*, each *Sản phẩm khác* tab shows that category's newest 8. Until then it shows
  the sample rows in `new_products.csv` / `products.csv`.
- The search box loads `search-index.json` the first time it opens (product names, codes, stones).

## Fonts — needs your action

The design uses three commercial fonts (names confirmed from the Canva PDF):

| Used for | Font in the design | Original typeface | Free stand-in used now |
|---|---|---|---|
| Almost all text | NANG Mont Regular / Bold | Mont (Fontfabric) | Montserrat |
| "Sản phẩm mới", "Sản phẩm khác" | 1FTV Mograph | Mograph | Lexend Light |
| Buttons | 1FTV VIP Cadiz | Cadiz (FontPeople) | Lexend Light |

The PDF only embeds the letters used on those pages, so the fonts can't be taken from it. To use the
real ones, put the font files in `static/fonts/` with one of these names (`.woff2` preferred; `.woff`,
`.ttf` and `.otf` also work):

- `NANGMont-Regular.woff2`, `NANGMont-Bold.woff2`
- `1FTVMograph.woff2`
- `1FTVVIPCadiz-Regular.woff2`

`build.py` detects them and switches automatically (it prints "Design fonts found: …"). **Make sure
the licence covers use on a website.** Canva's licence covers designs made in Canva, not websites;
the Vietnamese "NANG"/"1FTV" versions of Mont and Cadiz may not include a web licence. If no web
licence is available, the stand-ins are already tuned to the same sizes and line positions.

## How the layout matches Canva

- `style.css` is written in **design pixels**: `358u` = 358 px on the 1366 px Canva canvas. `build.py`
  converts `Nu` to `calc(N * var(--u))`. `--u` is 1px at ≥1366 px wide and scales down below that,
  so desktop is a scaled copy of the design. Below 900 px a stacked mobile layout takes over (the Canva
  file has no mobile design, so that part is my own).
- Positions and sizes come from the Canva PDF export (text baselines, image frames) and the Canva
  layout data. The font `@font-face` rules override ascent/descent so every line sits on the design's
  baseline with either the real font or the stand-in (see `DESIGN_FONTS` in `build.py`).

## Differences from the Canva file (deliberate)

- **Placeholders stay placeholders:** the grey "Sản phẩm mới" boxes and the navy collection cards show
  exactly as designed until pictures are added in `new_products.csv` / `collections.csv`.
- **Hero dots** show one dot per slide in `hero.csv`. The design shows 3 dots but contains only 2
  banner pictures; add a third row to get a third dot.
- **Dropdown spacing** for "Bộ sưu tập" and "Chuyện của Juney" uses the same padding as
  "Trang sức" (the mockups differed by ~8 px), and the "Bộ sưu tập" box attaches to the menu line
  instead of floating 9 px below it, so the mouse can move into it without the box closing.
- Text typos fixed: the extra spaces in the first story paragraph and the space before the full stop
  in "…tự nhiên nhất ." are gone.
- Added behaviour the mockup implies: hover/tap menus, a working search box (searches product and
  stone names), auto-rotating hero, slider arrows, clickable product tabs.
- The middle ring photo in "Sản phẩm khác" is only 146 px in the Canva file and will look soft on
  high-resolution screens; a larger original (≥ 600×600) is worth uploading.
- Pages 6–10: the first card row on page 6 is 15 px to the right of the other rows in the mockup, and
  the filter sidebar sits 10 px further left on page 7 than on pages 8–9; the site uses the majority
  positions. The last folding section on page 10 is 9 px shorter than the others; all three are the
  same height here. Product titles are the full product name from the sheet, so long names wrap onto
  a second line and push the rest down. Thumbnails wrap three per row when a product has more than
  three photos.
- Added: sort menu (newest, price up, price down — the mockup shows only the button), "Xem thêm"
  after 18 filter values, a "Xoá bộ lọc" link, and "Trang trước" on pages after the first.
