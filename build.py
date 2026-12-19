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
import unicodedata
from functools import partial
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, pass_context
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
IMAGES = ROOT / "images"
STATIC = ROOT / "static"
TEMPLATES = ROOT / "templates"
DIST = ROOT / "dist"
ITEMS = CONTENT / "items"                 # written by sync.py from the Google Sheets
PHOTOS = ROOT / ".cache" / "photos"       # written by sync.py from Google Drive (not in git)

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
            r["sold"] = False
            out.append(r)
        return out

    categories = []
    for r in read_csv("categories.csv", ["category", "slug", "drive_folder", "code_prefix", "filter_frame_label",
                                          "title", "description"]):
        if not r["category"]:
            continue
        where = f"categories.csv line {r['_line']}"
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", r["slug"]):
            errors.append(f"{where}: slug '{r['slug']}' must be lower-case letters, digits and '-' (e.g. vong-tay)")
        if not re.fullmatch(r"[A-Z]{2,6}", r["code_prefix"]):
            errors.append(f"{where}: code_prefix '{r['code_prefix']}' must be 2-6 capital letters (e.g. RING)")
        categories.append({
            "name": r["category"], "slug": r["slug"], "link": f"{r['slug']}/", "prefix": r["code_prefix"],
            "title": r["title"] or r["category"].capitalize(), "description": r["description"],
            "frame_label": r["filter_frame_label"] or "Chất liệu", "products": [], "items": [],
        })
    for key in ("slug", "prefix"):
        seen = [c[key] for c in categories]
        for dup in {v for v in seen if seen.count(v) > 1}:
            errors.append(f"categories.csv: '{dup}' is used twice in column {key}")
    cat_index = {c["name"].lower(): c for c in categories}

    # Products from the Google Sheets (snapshots written by sync.py)
    items = load_items(categories)
    for c in categories:
        c["items"] = [it for it in items if it["category"] is c]

    # Homepage sliders: real products when there are any, otherwise the sample rows in the CSVs
    new_items = sorted((it for it in items if it["is_new"]), key=lambda it: (it["sold"], -it["num"]))
    new_products = new_items[:12] or product_rows("new_products.csv", ["name", "price", "old_price", "image", "link"])
    samples: dict[str, list] = {}
    for p in product_rows("products.csv", ["category", "name", "price", "old_price", "image", "link"]):
        cat = cat_index.get(p["category"].lower())
        if cat is None:
            errors.append(
                f"products.csv line {p['_line']}: category '{p['category']}' is not in categories.csv "
                f"(choose one of: {', '.join(c['name'] for c in categories)})"
            )
            continue
        samples.setdefault(cat["slug"], []).append(p)
    for c in categories:
        c["products"] = sorted(c["items"], key=lambda it: (it["sold"], -it["num"]))[:8] or samples.get(c["slug"], [])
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

    # Search index (search-index.json, loaded when the search box opens). Links are relative to the site root.
    search_index = []
    for it in items:
        search_index.append({"n": it["name"], "k": " ".join([it["code"], it["stone"], it["colour"], it["category"]["name"]]),
                             "p": it["price_text"], "i": it["image_url"], "l": it["link"]})
    shown_samples = [p for p in new_products + [p for c in categories for p in c["products"]] if "code" not in p]
    for p in shown_samples:
        search_index.append({"n": p["name"], "k": "", "p": p.get("price", ""), "i": p["image_url"], "l": p["link"]})
    for c in categories:
        search_index.append({"n": c["title"].rstrip("."), "k": c["name"], "p": "", "i": "", "l": c["link"]})
    for s in stones:
        search_index.append({"n": f"{s['name']} {s['english_name']}".strip(), "k": "", "p": "", "i": s["image_url"],
                             "l": s["link"]})

    # Product-page texts (site.csv), with defaults so older site.csv files keep working
    facebook = next((s["link"] for s in social if s["name"].lower() == "facebook"), "#")
    defaults = {
        "order_button": "Đặt mua ngay", "order_link": facebook, "sold_label": "Đã bán",
        "sold_note": "Mẫu này đã có chủ. Nhắn Juney để được tư vấn mẫu tương tự nhé.",
        "description_title": "Mô tả sản phẩm", "shipping_title": "Vận chuyển", "shipping_text": "",
        "returns_title": "Chính sách đổi trả", "returns_text": "",
        "related_title": "Thêm vài mẫu thiết kế Juney nghĩ bạn sẽ thích.",
        "category_empty": "Sản phẩm đang được cập nhật, bạn quay lại sau nhé.",
        "filter_empty": "Không có sản phẩm phù hợp với bộ lọc.",
    }
    for k, v in defaults.items():
        if not site.get(k):
            site[k] = v

    return {
        "site": site, "hero": hero, "menus": menus,
        "nav_lefts": NAV_LEFTS if len(menus) == len(NAV_LEFTS) else None, "new_products": new_products,
        "categories": categories, "tab_lefts": tab_lefts, "collections": collections,
        "stones": stones, "footer_cols": footer_cols, "social": social, "items": items,
        "search_index": search_index,
    }


# --------------------------------------------------------------------------- products (from sync.py)
ITEM_COLUMNS = ["code", "name", "status", "price", "sale_price", "stone", "colour", "frame", "cut", "shape",
                "stone_size", "size", "for_who", "collection", "is_new", "description"]
FILTER_GROUPS = [  # (field, URL parameter, label; None = use the category's frame label)
    ("stone", "da", "Loại đá"), ("colour", "mau", "Sắc màu đá"), ("frame", "khung", None), ("for_who", "cho", "Dành cho"),
]
SPEC_ROWS = [("code", "Mã sản phẩm"), ("stone", "Loại đá"), ("colour", "Sắc màu đá"), ("frame", None),
             ("cut", "Kiểu mài"), ("shape", "Hình dáng"), ("stone_size", "Kích thước đá"), ("size", "Size"),
             ("for_who", "Dành cho"), ("collection", "Bộ sưu tập")]


def fold(text: str) -> str:
    text = unicodedata.normalize("NFD", text).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in text if unicodedata.category(c) != "Mn").lower().strip()


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")


def vnd(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def load_items(categories: list[dict]) -> list[dict]:
    """Read content/items/<slug>.csv and the photo index. Missing files simply mean 'no products yet'."""
    photo_index = {}
    index_file = PHOTOS / "index.json"
    if index_file.exists():
        photo_index = json.loads(index_file.read_text(encoding="utf-8"))
    else:
        warnings.append("no product photos found (.cache/photos); run sync.py to download them")
    items = []
    for cat in categories:
        path = ITEMS / f"{cat['slug']}.csv"
        if not path.exists():
            continue
        for r in read_csv(f"items/{cat['slug']}.csv", ITEM_COLUMNS):
            where = f"items/{cat['slug']}.csv line {r['_line']}"
            m = re.fullmatch(rf"{cat['prefix']}_(\d{{4}})", r["code"])
            if not m or r["status"] not in ("available", "sold") or not r["price"].isdigit():
                errors.append(f"{where}: unexpected value (this file is written by sync.py; do not edit it by hand)")
                continue
            price, sale = int(r["price"]), int(r["sale_price"]) if r["sale_price"].isdigit() else None
            photos = [{"sm": f"photos/{p['sm']}", "lg": f"photos/{p['lg']}"} for p in photo_index.get(r["code"], [])]
            frame = r["frame"]
            kicker = frame if fold(frame).startswith(fold(cat["name"])) else f"{cat['name']} {frame}".strip()
            it = {
                **{k: r[k] for k in ITEM_COLUMNS}, "category": cat, "num": int(m.group(1)),
                "slug": r["code"].lower().replace("_", "-"), "sold": r["status"] == "sold", "is_new": r["is_new"] == "yes",
                "price": price, "sale": sale, "current": sale or price,
                "price_text": vnd(sale or price), "old_price": vnd(price) if sale else "",
                "photos": photos, "image_url": photos[0]["sm"] if photos else "", "kicker": kicker.upper() + ".",
                "paragraphs": [p.strip() for p in r["description"].split("\n") if p.strip()],
                "specs": [(label or cat["frame_label"], r[key]) for key, label in SPEC_ROWS if r[key]],
            }
            it["link"] = f"san-pham/{it['slug']}/"
            it["filters"] = {f: [slugify(v) for v in it[f].split(",") if v.strip()] for f, _, _ in FILTER_GROUPS}
            items.append(it)
    return items


def category_filters(cat: dict) -> list[dict]:
    groups = []
    for field, param, label in FILTER_GROUPS:
        values: dict[str, str] = {}
        for it in cat["items"]:
            for v in it[field].split(","):
                if v.strip():
                    values.setdefault(slugify(v), v.strip())
        if field == "for_who" and len(values) < 2:
            continue  # only useful when there is a choice
        if not values:
            continue
        order = sorted(values.items(), key=lambda kv: (fold(kv[1]) in ("khac", "khac nua"), fold(kv[1])))
        groups.append({"field": field, "param": param, "label": label or cat["frame_label"],
                       "values": [{"slug": s, "label": v} for s, v in order]})
    return groups


def item_attrs(it: dict) -> Markup:
    attrs = {"data-item": "", "data-num": it["num"], "data-price": it["current"], "data-sold": int(it["sold"])}
    for field, _, _ in FILTER_GROUPS:
        attrs[f"data-{field.replace('_', '-')}"] = "|".join(it["filters"][field])
    return Markup("".join(f' {k}="{escape(v)}"' if v != "" else f" {k}" for k, v in attrs.items()))


def related_items(it: dict, items: list[dict], n: int = 4) -> list[dict]:
    """Same category first (same stone first, then nearest code), available before sold; top up from others."""
    def rank(o):
        return (o["sold"], o["category"] is not it["category"], o["stone"] != it["stone"], abs(o["num"] - it["num"]))
    return sorted((o for o in items if o is not it), key=rank)[:n]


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

    # product photos: copy only the ones in use
    (DIST / "photos").mkdir()
    for it in ctx["items"]:
        for p in it["photos"]:
            for f in (p["sm"], p["lg"]):
                src = PHOTOS / Path(f).name
                if src.exists():
                    shutil.copy2(src, DIST / f)
                else:
                    warnings.append(f"photo {src.name} for {it['code']} is missing; run sync.py again")
    (DIST / "search-index.json").write_text(json.dumps(ctx.pop("search_index"), ensure_ascii=False), encoding="utf-8")

    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)

    @pass_context
    def url(context, link: str) -> str:
        """Make a link from a CSV or the build work from any page depth ('nhan/' -> '../nhan/')."""
        link = (link or "").strip() or "#"
        if link == "#" or re.match(r"^([a-z][a-z0-9+.-]*:|//|/)", link, re.I):
            return link
        return context["root"] + link

    env.filters["u"] = url
    site = ctx["site"]

    def render(template: str, out: str, **extra) -> None:
        depth = out.count("/")
        html = env.get_template(template).render(**ctx, root="../" * depth, **extra)
        path = DIST / out
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")

    hero_img = ctx["hero"][0]["image"]
    render("index.html", "index.html",
           page={"title": site["page_title"], "description": site["meta_description"], "image": hero_img})
    for cat in ctx["categories"]:
        listed = sorted(cat["items"], key=lambda it: (it["sold"], -it["num"]))
        render("category.html", f"{cat['slug']}/index.html", cat=cat, listed=listed,
               filters=category_filters(cat), item_attrs=item_attrs,
               page={"title": f"{cat['title'].rstrip('.')} – Tiệm Nhà Juney",
                     "description": cat["description"] or site["meta_description"],
                     "image": listed[0]["image_url"] if listed and listed[0]["image_url"] else hero_img})
    for it in ctx["items"]:
        desc = " ".join(it["paragraphs"]) or f"{it['name']} – {it['category']['name']} đá thiên nhiên Tiệm Nhà Juney."
        render("product.html", f"san-pham/{it['slug']}/index.html", it=it,
               related=related_items(it, ctx["items"]), product_json=product_json(it, desc, site.get("site_url", "")),
               page={"title": f"{it['name']} – Tiệm Nhà Juney", "description": desc[:300],
                     "image": it["photos"][0]["lg"] if it["photos"] else hero_img})
    for w in warnings:
        print(f"warning: {w}")
    print(f"Built {DIST}: homepage, {len(ctx['categories'])} category pages, {len(ctx['items'])} product pages")
    return True


def product_json(it: dict, desc: str, site_url: str) -> Markup:
    """schema.org Product data, so Google can show the price and stock in search results."""
    data = {
        "@context": "https://schema.org", "@type": "Product", "name": it["name"], "sku": it["code"],
        "description": desc, "category": it["category"]["name"], "brand": {"@type": "Brand", "name": "Tiệm Nhà Juney"},
        "offers": {"@type": "Offer", "priceCurrency": "VND", "price": it["current"],
                   "availability": "https://schema.org/" + ("SoldOut" if it["sold"] else "InStock")},
    }
    if it["photos"]:
        base = site_url.rstrip("/") + "/" if site_url else ""
        data["image"] = [base + p["lg"] for p in it["photos"]]
    return Markup(json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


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
