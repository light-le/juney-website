#!/usr/bin/env python3
"""Build the Juney website from the CSV files in content/.

    python build.py            # build into dist/
    python build.py --serve    # build, then preview at http://localhost:8000

The script checks every CSV before building. If something is wrong (a missing
column, a picture that is not in images/, ...) it prints what to fix and exits
with an error, so GitHub Actions never deploys a broken page.
"""
from __future__ import annotations

import argparse
import csv
import http.server
import json
import re
import shutil
import socketserver
import sys
from functools import partial
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
IMAGES = ROOT / "images"
STATIC = ROOT / "static"
TEMPLATES = ROOT / "templates"
DIST = ROOT / "dist"

errors: list[str] = []
warnings: list[str] = []

# Column widths (design px) of the "CHỌN THEO ĐÁ" mega menu in the Canva design.
MEGA_COLUMN_WIDTHS = [180, 189, 225, 308, 159, 238]
# Left edge (design px, relative to the first item) of each top menu item in the Canva design.
NAV_LEFTS = [0, 158.3, 357.0, 518.1]
# Left edge (design px) of each "SẢN PHẨM KHÁC" tab in the Canva design.
TAB_LEFTS = [238, 366, 575, 785]


# --------------------------------------------------------------------------- CSV
def read_csv(name: str, required: list[str]) -> list[dict]:
    path = CONTENT / name
    if not path.exists():
        errors.append(f"{name}: file is missing")
        return []
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        errors.append(
            f"{name}: not saved as UTF-8, so Vietnamese letters would break. "
            "In Excel use 'Save As > CSV UTF-8'; Google Sheets is always fine."
        )
        return []
    reader = csv.DictReader(text.splitlines())
    headers = [h.strip() for h in (reader.fieldnames or [])]
    missing = [c for c in required if c not in headers]
    if missing:
        errors.append(f"{name}: missing column(s) {', '.join(missing)} (first row must be: {', '.join(required)})")
        return []
    rows = []
    for line_no, row in enumerate(reader, start=2):
        clean = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        if not any(clean.values()):
            continue  # skip blank lines
        clean["_line"] = line_no
        rows.append(clean)
    return rows


def image_url(value: str, where: str, required: bool = False) -> str:
    """Turn a CSV picture value into a URL. Empty -> '' (the page shows a placeholder)."""
    if not value:
        if required:
            errors.append(f"{where}: a picture is required here")
        return ""
    if re.match(r"^(https?:)?//", value):
        return value
    name = value.removeprefix("images/").lstrip("/")
    if not (IMAGES / name).is_file():
        errors.append(f"{where}: picture '{value}' is not in the images/ folder (check spelling and upper/lower case)")
    return f"images/{name}"


def lines(text: str) -> list[str]:
    """'hơi ấm|vùng baltic' -> ['hơi ấm', 'vùng baltic'] (| = forced line break)."""
    return [p.strip() for p in text.split("|") if p.strip()]


# --------------------------------------------------------------------------- content
def load_content() -> dict:
    site_rows = read_csv("site.csv", ["key", "value"])
    site = {r["key"]: r["value"] for r in site_rows}
    required_keys = [
        "page_title", "logo_image", "search_placeholder", "intro_heading", "intro_text",
        "new_products_title", "other_products_eyebrow", "other_products_button",
        "collections_title", "collections_button", "stones_title", "stones_button",
        "story_title", "footer_connect_title", "promo_title",
    ]
    for k in required_keys:
        if not site.get(k):
            errors.append(f"site.csv: row '{k}' is missing or empty")
    site.setdefault("meta_description", "")
    site.setdefault("search_no_results", "")
    site.setdefault("other_products_empty", "")
    site["logo_url"] = image_url(site.get("logo_image", ""), "site.csv logo_image", required=True)

    # Hero slides
    hero = []
    for r in read_csv("hero.csv", ["image", "alt", "link", "position"]):
        pos = r["position"].lower() or "behind_menu"
        if pos not in ("behind_menu", "below_menu"):
            errors.append(f"hero.csv line {r['_line']}: position must be behind_menu or below_menu")
        hero.append({
            "image": image_url(r["image"], f"hero.csv line {r['_line']}", required=True),
            "alt": r["alt"], "link": r["link"], "position": pos,
        })
    if not hero:
        errors.append("hero.csv: add at least one slide")

    # Navigation
    menus: list[dict] = []
    by_name: dict[str, dict] = {}
    for r in read_csv("nav.csv", ["menu", "column", "heading", "label", "link"]):
        if not r["menu"] or not r["label"]:
            errors.append(f"nav.csv line {r['_line']}: 'menu' and 'label' are required")
            continue
        m = by_name.get(r["menu"])
        if m is None:
            m = {"label": r["menu"], "columns": {}, "id": f"menu-{len(menus) + 1}"}
            by_name[r["menu"]] = m
            menus.append(m)
        col = r["column"] or "1"
        m["columns"].setdefault(col, []).append(r)
    for m in menus:
        cols = []
        prev_heading = ""
        for _, items in m["columns"].items():
            groups: list[dict] = []
            for it in items:
                if not groups or groups[-1]["heading"] != it["heading"]:
                    groups.append({"heading": it["heading"], "items": [], "continued": False})
                groups[-1]["items"].append({"label": it["label"], "link": it["link"] or "#"})
            # A column whose first group repeats the previous column's heading is a continuation:
            # leave the heading space empty so the items line up.
            if groups[0]["heading"] and groups[0]["heading"] == prev_heading:
                groups[0]["continued"] = True
            prev_heading = groups[-1]["heading"]
            cols.append(groups)
        m["cols"] = cols
        has_headings = any(g["heading"] for c in cols for g in c)
        m["mega"] = has_headings or len(cols) > 2
        if m["mega"]:
            widths = MEGA_COLUMN_WIDTHS if len(cols) == len(MEGA_COLUMN_WIDTHS) else [round(1232 / len(cols))] * len(cols)
            m["widths"] = widths
        del m["columns"]

    def product_rows(name: str, cols: list[str]) -> list[dict]:
        out = []
        for r in read_csv(name, cols):
            if not r["name"]:
                errors.append(f"{name} line {r['_line']}: 'name' is required")
                continue
            r["image_url"] = image_url(r.get("image", ""), f"{name} line {r['_line']}")
            r["link"] = r.get("link") or "#"
            out.append(r)
        return out

    new_products = product_rows("new_products.csv", ["name", "price", "old_price", "image", "link"])

    categories = []
    for r in read_csv("categories.csv", ["category", "link"]):
        if r["category"]:
            categories.append({"name": r["category"], "link": r["link"] or "#", "products": []})
    cat_index = {c["name"].lower(): c for c in categories}
    for p in product_rows("products.csv", ["category", "name", "price", "old_price", "image", "link"]):
        cat = cat_index.get(p["category"].lower())
        if cat is None:
            errors.append(
                f"products.csv line {p['_line']}: category '{p['category']}' is not in categories.csv "
                f"(choose one of: {', '.join(c['name'] for c in categories)})"
            )
            continue
        cat["products"].append(p)
    tab_lefts = TAB_LEFTS if len(categories) == len(TAB_LEFTS) else None

    collections = []
    for r in read_csv("collections.csv", ["title", "image", "link"]):
        collections.append({
            "title": lines(r["title"]),
            "image_url": image_url(r["image"], f"collections.csv line {r['_line']}"),
            "link": r["link"] or "#",
        })

    stones = []
    for r in read_csv("stones.csv", ["name", "english_name", "image", "link"]):
        stones.append({
            "name": r["name"], "english_name": r["english_name"],
            "image_url": image_url(r["image"], f"stones.csv line {r['_line']}", required=True),
            "link": r["link"] or "#",
        })

    footer_cols: list[dict] = []
    for r in read_csv("footer_links.csv", ["column", "label", "link"]):
        if not footer_cols or footer_cols[-1]["title"] != r["column"]:
            footer_cols.append({"title": r["column"], "links": []})
        footer_cols[-1]["links"].append({"label": r["label"], "link": r["link"] or "#"})

    social = []
    for r in read_csv("social.csv", ["name", "icon", "link"]):
        social.append({
            "name": r["name"],
            "icon": image_url(r["icon"], f"social.csv line {r['_line']}", required=True),
            "link": r["link"] or "#",
        })

    # Small search index (product names) for the search box.
    search_index = []
    for p in new_products + [p for c in categories for p in c["products"]]:
        search_index.append({"n": p["name"], "p": p.get("price", ""), "i": p["image_url"], "l": p["link"]})
    for s in stones:
        search_index.append({"n": f"{s['name']} {s['english_name']}".strip(), "p": "", "i": s["image_url"], "l": s["link"]})

    return {
        "site": site, "hero": hero, "menus": menus,
        "nav_lefts": NAV_LEFTS if len(menus) == len(NAV_LEFTS) else None, "new_products": new_products,
        "categories": categories, "tab_lefts": tab_lefts, "collections": collections,
        "stones": stones, "footer_cols": footer_cols, "social": social,
        "search_index_json": json.dumps(search_index, ensure_ascii=False).replace("</", "<\\/"),
    }


# --------------------------------------------------------------------------- fonts
# The Canva design uses three commercial fonts. Drop licensed web-font files into
# static/fonts/ with one of these file names (.woff2 preferred, .woff/.ttf/.otf also work)
# and they are used automatically. Until then the free look-alikes below are used.
#
# family, weight, accepted file names, (ascent, descent) from the Canva PDF
DESIGN_FONTS = [
    ("NANG Mont", 400, ["NANGMont-Regular", "NANG-Mont-Regular", "NANGMont"], (72.5, 17.5)),
    ("NANG Mont", 700, ["NANGMont-Bold", "NANG-Mont-Bold"], (72.5, 17.5)),
    ("1FTV Mograph", 400, ["1FTVMograph", "1FTVMograph-Regular", "1FTV-Mograph"], (70.1, 25.0)),
    ("1FTV VIP Cadiz", 400, ["1FTVVIPCadiz-Regular", "1FTVVIPCadiz", "1FTV-VIP-Cadiz"], (106.3, 21.8)),
]
# Free (SIL Open Font License) stand-ins, in static/fonts/fallback/.
# size-adjust makes them roughly as wide as the originals; the metric overrides put
# every line on the same baseline as the original font, so the layout does not move.
FALLBACK_FONTS = [
    ("NANG Mont", 400, "montserrat", 400, 96.5),
    ("NANG Mont", 700, "montserrat", 700, 96),
    ("1FTV Mograph", 400, "lexend", 300, 95),
    ("1FTV VIP Cadiz", 400, "lexend", 300, 95),
]
UNICODE_RANGES = {
    "latin": "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,"
             "U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
    "latin-ext": "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,"
                 "U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF",
    "vietnamese": "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,"
                  "U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB",
}
FONT_FORMATS = {".woff2": "woff2", ".woff": "woff", ".ttf": "truetype", ".otf": "opentype"}


def metrics(asc: float, desc: float, size_adjust: float = 100) -> str:
    k = 100 / size_adjust
    return f"ascent-override:{asc * k:.2f}%;descent-override:{desc * k:.2f}%;line-gap-override:0%;"


def fonts_css() -> str:
    out = ["/* Generated by build.py. Do not edit; see DESIGN_FONTS in build.py. */"]
    found = []
    for family, weight, names, (asc, desc) in DESIGN_FONTS:
        srcs = []
        for name in names:
            for ext, fmt in FONT_FORMATS.items():
                if (STATIC / "fonts" / f"{name}{ext}").is_file():
                    srcs.append(f'url("fonts/{name}{ext}") format("{fmt}")')
        if srcs:
            found.append(f"{family} {weight}")
            out.append(f'@font-face{{font-family:"{family}";font-weight:{weight};font-style:normal;'
                       f'font-display:swap;src:{",".join(srcs)};{metrics(asc, desc)}}}')
    asc_desc = {f: m for f, _, _, m in DESIGN_FONTS}
    for family, weight, file_family, file_weight, size_adjust in FALLBACK_FONTS:
        asc, desc = asc_desc[family]
        for subset, rng in UNICODE_RANGES.items():
            out.append(f'@font-face{{font-family:"{family} Fallback";font-weight:{weight};font-style:normal;'
                       f'font-display:swap;src:url("fonts/fallback/{file_family}-{subset}-{file_weight}-normal.woff2") '
                       f'format("woff2");unicode-range:{rng};size-adjust:{size_adjust}%;{metrics(asc, desc, size_adjust)}}}')
    print("Design fonts found:", ", ".join(found) if found else "none (using free look-alike fonts)")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- CSS
UNIT_RE = re.compile(r"(?<![\w.#-])(-?\d*\.?\d+)u(?![\w-])")


def compile_css(src: str) -> str:
    """'358u' (design px) -> 'calc(358 * var(--u))'. See the note at the top of style.css."""
    return UNIT_RE.sub(lambda m: f"calc({m.group(1)} * var(--u))", src)


# --------------------------------------------------------------------------- build
def build() -> bool:
    ctx = load_content()
    for w in warnings:
        print(f"warning: {w}")
    if errors:
        print("\nThe site was NOT built. Please fix these in the content files:\n", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return False

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(STATIC, DIST, ignore=shutil.ignore_patterns("*.css"))
    shutil.copytree(IMAGES, DIST / "images")
    for css in STATIC.rglob("*.css"):
        out = DIST / css.relative_to(STATIC)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(compile_css(css.read_text(encoding="utf-8")), encoding="utf-8")
    (DIST / "fonts.css").write_text(fonts_css(), encoding="utf-8")

    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    html = env.get_template("index.html").render(**ctx)
    (DIST / "index.html").write_text(html, encoding="utf-8")
    print(f"Built {DIST / 'index.html'}")
    return True


def serve(port: int) -> None:
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(DIST))
    with socketserver.TCPServer(("", port), handler) as httpd:
        print(f"Preview: http://localhost:{port}  (Ctrl+C to stop)")
        httpd.serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serve", action="store_true", help="preview the built site locally")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    if not build():
        sys.exit(1)
    if args.serve:
        serve(args.port)
