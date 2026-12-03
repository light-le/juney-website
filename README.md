# Tiệm Nhà Juney — website

Static homepage recreated from the Canva design **"Website Juney"** (pages 1–5: the homepage and its
menu / search states). All text and picture links live in CSV files so they can be edited without
touching code.

| Environment | Where | When |
|---|---|---|
| **Dev** | GitHub Pages — `https://<user>.github.io/<repo>/` | every push to `main` (`deploy-dev-github-pages.yml`) |
| **Prod** | Cloudflare Pages | not active yet; manual run only (`deploy-prod-cloudflare.yml`) |

```
content/          ← the CSV files the shop owner edits (guide: HUONG-DAN-NOI-DUNG.md)
images/           ← photos, logo, social icons referenced from the CSVs
static/           ← code assets: css/, js/, icons/ (UI icons), fonts/, _headers (Cloudflare cache rules)
templates/        ← index.html (Jinja2)
build.py          ← validates the CSVs and renders everything into dist/
.github/workflows/      ← deploy-dev-github-pages.yml, deploy-prod-cloudflare.yml
```

## Run it locally

```bash
pip install -r requirements.txt
python build.py --serve        # builds into dist/ and serves http://localhost:8000
```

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
