#!/usr/bin/env python3
"""Pull product data and photos from Google Drive into the repo.

    python sync.py                  # uses the service account in GOOGLE_SERVICE_ACCOUNT_KEY
    python sync.py --local DIR      # same, but reads a local copy of the Drive folder (for testing)

What it does
  1. Finds juney_website/Categories/<folder> for every row of content/categories.csv.
  2. Reads the product sheet in each folder and checks it. Any mistake stops the sync with a
     message in Vietnamese, and nothing is changed, so the website keeps its last good version.
  3. Writes the visible products (not "Ẩn", without the internal-notes column) to
     content/items/<slug>.csv. These snapshots are committed, so the repo keeps a history.
  4. Downloads only photos that are new or changed since the last run (Drive checksum),
     and saves two WebP sizes in .cache/photos/. Photos deleted in Drive are removed.

It prints a summary (also written to the GitHub job summary) and sets the step outputs
changed=true|false (skip deploying when nothing changed) and photos_changed=true|false
(save the photo cache only when it changed), plus photos_hash for the cache key.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import hashlib
import io
import json
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
ITEMS_DIR = CONTENT / "items"
CACHE = ROOT / ".cache" / "photos"
MANIFEST = CACHE / "manifest.json"
INDEX = CACHE / "index.json"

DRIVE_ROOT_ID = os.environ.get("DRIVE_ROOT_FOLDER_ID", "1EqrpLR5H_4wZS3Mjk3DjHBFuG5yRViXe")  # juney_website
CATEGORIES_FOLDER = "Categories"
SHEET_TAB = "Sản phẩm"
SIZES = {"sm": 600, "lg": 1000}       # cards and thumbnails (300 px shown), product photo (450 px shown); 2x for sharp screens
WEBP_QUALITY = 82
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")

# Sheet header (accents and case ignored) -> snapshot column
HEADERS = {
    "ma san pham": "code",
    "ten san pham": "name",
    "trang thai": "status",
    "gia (vnd)": "price",
    "gia khuyen mai (vnd)": "sale_price",
    "loai da": "stone",
    "sac mau da": "colour",
    "khung nhan": "frame",
    "chat lieu": "frame",
    "kieu mai": "cut",
    "hinh dang": "shape",
    "kich thuoc da": "stone_size",
    "size": "size",
    "danh cho": "for_who",
    "bo suu tap": "collection",
    "san pham moi": "is_new",
    "mo ta": "description",
}
REQUIRED = ["code", "name", "status", "price"]
SNAPSHOT_COLUMNS = ["code", "name", "status", "price", "sale_price", "stone", "colour", "frame", "cut", "shape",
                    "stone_size", "size", "for_who", "collection", "is_new", "description"]
STATUS = {"dang ban": "available", "da ban": "sold", "an": "hidden"}


def fold(text: str) -> str:
    """Lower-case, strip Vietnamese accents and extra spaces, for forgiving comparisons."""
    text = unicodedata.normalize("NFD", str(text)).replace("đ", "d").replace("Đ", "D")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", text).strip().lower()


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- sources
class GoogleSource:
    """Reads Drive and Sheets with a service account (read-only)."""

    def __init__(self):
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession

        raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_KEY", "")
        if not raw:
            path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "")
            if not path:
                sys.exit("GOOGLE_SERVICE_ACCOUNT_KEY is not set (add it as a GitHub Actions secret).")
            raw = Path(path).read_text()
        info = json.loads(raw)
        creds = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/drive.readonly",
                          "https://www.googleapis.com/auth/spreadsheets.readonly"])
        self.http = AuthorizedSession(creds)
        self.who = info.get("client_email", "service account")

    def _get(self, url, **params):
        r = self.http.get(url, params=params, timeout=60)
        if r.status_code == 404:
            raise FileNotFoundError(url)
        r.raise_for_status()
        return r

    def children(self, folder_id: str) -> list[dict]:
        out, token = [], None
        while True:
            params = dict(q=f"'{folder_id}' in parents and trashed = false", pageSize=1000,
                          fields="nextPageToken,files(id,name,mimeType,md5Checksum,modifiedTime,size)",
                          supportsAllDrives="true", includeItemsFromAllDrives="true")
            if token:
                params["pageToken"] = token
            data = self._get("https://www.googleapis.com/drive/v3/files", **params).json()
            out += data.get("files", [])
            token = data.get("nextPageToken")
            if not token:
                return out

    def download(self, file: dict) -> bytes:
        return self._get(f"https://www.googleapis.com/drive/v3/files/{file['id']}", alt="media",
                         supportsAllDrives="true").content

    def sheet_rows(self, file: dict) -> list[list]:
        sid = file["id"]
        meta = self._get(f"https://sheets.googleapis.com/v4/spreadsheets/{sid}",
                         fields="sheets.properties.title").json()
        titles = [s["properties"]["title"] for s in meta.get("sheets", [])]
        tab = next((t for t in titles if fold(t) == fold(SHEET_TAB)), titles[0] if titles else SHEET_TAB)
        rng = quote(f"'{tab.replace(chr(39), chr(39) * 2)}'!A1:Z", safe="")
        data = self._get(f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{rng}",
                         valueRenderOption="UNFORMATTED_VALUE").json()
        return data.get("values", [])


class LocalSource:
    """Reads a local copy of the Drive folder: DIR/Categories/<Folder>/{photos, sheet.xlsx}."""

    def __init__(self, base: Path):
        self.base = base
        self.who = f"local folder {base}"

    def children(self, folder_id: str) -> list[dict]:
        path = self.base if folder_id == DRIVE_ROOT_ID else Path(folder_id)
        out = []
        for p in sorted(path.iterdir()):
            if p.is_dir():
                mime = "application/vnd.google-apps.folder"
            elif p.suffix.lower() == ".xlsx":
                mime = "application/vnd.google-apps.spreadsheet"
            else:
                mime = "image/jpeg" if p.suffix.lower() in IMAGE_EXT else "application/octet-stream"
            data = b"" if p.is_dir() else p.read_bytes()
            out.append(dict(id=str(p), name=p.stem if mime.endswith("spreadsheet") else p.name, mimeType=mime,
                            md5Checksum=hashlib.md5(data).hexdigest() if data else None,
                            modifiedTime=str(int(p.stat().st_mtime))))
        return out

    def download(self, file: dict) -> bytes:
        return Path(file["id"]).read_bytes()

    def sheet_rows(self, file: dict) -> list[list]:
        from openpyxl import load_workbook
        wb = load_workbook(file["id"], data_only=True, read_only=True)
        ws = next((wb[t] for t in wb.sheetnames if fold(t) == fold(SHEET_TAB)), wb.worksheets[0])
        return [[("" if v is None else v) for v in row] for row in ws.iter_rows(values_only=True)]


# --------------------------------------------------------------------------- sheets
def read_categories() -> list[dict]:
    with open(CONTENT / "categories.csv", encoding="utf-8-sig") as f:
        return [{k.strip(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f) if any(r.values())]


def parse_price(value, where: str, label: str, report: Report, required: bool):
    if value in ("", None):
        if required:
            report.errors.append(f"{where}: thiếu {label}.")
        return None
    if isinstance(value, (int, float)):
        n = int(round(value))
    else:
        digits = re.sub(r"[.,\sđĐvndVND]", "", str(value))
        if not digits.isdigit():
            report.errors.append(f"{where}: {label} «{value}» không phải là số. Chỉ gõ số, ví dụ 1088000.")
            return None
        n = int(digits)
    if n <= 0 and required:
        report.errors.append(f"{where}: {label} phải lớn hơn 0.")
    return n


def parse_sheet(rows: list[list], cat: dict, sheet_name: str, report: Report) -> list[dict]:
    if not rows:
        report.errors.append(f"«{sheet_name}»: bảng trống, không tìm thấy dòng tên cột.")
        return []
    header = [fold(h) for h in rows[0]]
    cols: dict[str, int] = {}
    for i, h in enumerate(header):
        key = HEADERS.get(h)
        if key and key not in cols:
            cols[key] = i
    missing = [k for k in REQUIRED if k not in cols]
    if missing:
        names = {"code": "Mã sản phẩm", "name": "Tên sản phẩm", "status": "Trạng thái", "price": "Giá (VNĐ)"}
        report.errors.append(f"«{sheet_name}»: không tìm thấy cột {', '.join(names[m] for m in missing)}. "
                             "Đừng đổi tên dòng tiêu đề (dòng 1).")
        return []

    prefix = cat["code_prefix"].upper()
    code_re = re.compile(rf"^{prefix}[_\- ]?(\d{{4}})$", re.I)
    items = []
    for n, row in enumerate(rows[1:], start=2):
        cell = lambda key: (row[cols[key]] if key in cols and cols[key] < len(row) else "")
        values = {k: cell(k) for k in HEADERS.values()}
        if all(str(v).strip() == "" for v in values.values()):
            continue
        where = f"«{sheet_name}», dòng {n}"
        code_raw = str(values["code"]).strip()
        status_raw = str(values["status"]).strip()
        status = STATUS.get(fold(status_raw))
        if not code_raw:
            report.errors.append(f"{where}: thiếu Mã sản phẩm.")
            continue
        m = code_re.match(code_raw)
        if not m:
            report.errors.append(f"{where}: mã «{code_raw}» không đúng dạng {prefix}_0001.")
            continue
        code = f"{prefix}_{m.group(1)}"
        if status is None:
            report.errors.append(f"{where} ({code}): trạng thái «{status_raw}» không hợp lệ. "
                                 "Chọn Đang bán, Đã bán hoặc Ẩn.")
            continue
        item = {"code": code, "status": status, "_row": n, "_where": where}
        if status == "hidden":
            items.append(item)
            continue
        name = str(values["name"]).strip()
        if not name:
            report.errors.append(f"{where} ({code}): thiếu Tên sản phẩm.")
        price = parse_price(values["price"], f"{where} ({code})", "Giá", report, required=True)
        sale = parse_price(values["sale_price"], f"{where} ({code})", "Giá khuyến mãi", report, required=False)
        if price and sale and sale >= price:
            report.warnings.append(f"{where} ({code}): giá khuyến mãi không thấp hơn giá gốc, website chỉ hiện một giá.")
            sale = None
        item.update(
            name=name, price=price or "", sale_price=sale or "",
            stone=str(values["stone"]).strip(), colour=str(values["colour"]).strip(),
            frame=str(values["frame"]).strip(), cut=str(values["cut"]).strip(), shape=str(values["shape"]).strip(),
            stone_size=str(values["stone_size"]).strip(), size=str(values["size"]).strip(),
            for_who=str(values["for_who"]).strip(), collection=str(values["collection"]).strip(),
            is_new="yes" if fold(values["is_new"]) in ("co", "x", "yes", "true", "1") else "",
            description=str(values["description"]).strip(),
        )
        items.append(item)
    return items


# --------------------------------------------------------------------------- photos
PHOTO_RE = r"^(?P<code>{prefix})[_\- ]?(?P<num>\d{{4}})(?:[_\- ]*\(?(?P<n>\d{{1,3}})\)?)?[^.]*\.(?P<ext>[a-z0-9]+)$"


def photo_key(name: str, prefix: str):
    m = re.match(PHOTO_RE.format(prefix=prefix), name.strip(), re.I)
    if not m:
        return None
    return f"{prefix.upper()}_{m.group('num')}", int(m.group("n") or 1)


def make_sizes(data: bytes, stem: str) -> dict:
    im = Image.open(io.BytesIO(data))
    im = ImageOps.exif_transpose(im).convert("RGB")
    out = {}
    for label, px in SIZES.items():
        copy = im.copy()
        copy.thumbnail((px, px), Image.LANCZOS)
        name = f"{stem}-{label}.webp"
        copy.save(CACHE / name, "WEBP", quality=WEBP_QUALITY, method=6)
        out[label] = name
    out["w"], out["h"] = im.size
    return out


# --------------------------------------------------------------------------- main
def find_child(src, parent_id: str, name: str, folder=True):
    for f in src.children(parent_id):
        is_folder = f["mimeType"] == "application/vnd.google-apps.folder"
        if is_folder == folder and fold(f["name"]) == fold(name):
            return f
    return None


def walk_images(src, folder_id: str) -> list[dict]:
    out, queue = [], [folder_id]
    while queue:
        for f in src.children(queue.pop()):
            if f["mimeType"] == "application/vnd.google-apps.folder":
                queue.append(f["id"])
            elif f["mimeType"].startswith("image/") or f["name"].lower().endswith(IMAGE_EXT):
                out.append(f)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--local", type=Path, help="read a local copy of the Drive folder instead of Google")
    args = ap.parse_args()
    src = LocalSource(args.local) if args.local else GoogleSource()
    report = Report()
    report.notes.append(f"Nguồn: {src.who}")

    cats = read_categories()
    cat_root = find_child(src, DRIVE_ROOT_ID, CATEGORIES_FOLDER)
    if not cat_root:
        report.errors.append(f"Không tìm thấy thư mục «{CATEGORIES_FOLDER}» trong juney_website "
                             "(hoặc chưa chia sẻ thư mục juney_website cho tài khoản dịch vụ).")
        return finish(report, changed=False)

    all_items: dict[str, list[dict]] = {}
    images_by_cat: dict[str, list[dict]] = {}
    seen_codes: dict[str, str] = {}
    for cat in cats:
        folder = find_child(src, cat_root["id"], cat["drive_folder"])
        if not folder:
            report.errors.append(f"Không tìm thấy thư mục «{cat['drive_folder']}» trong {CATEGORIES_FOLDER}.")
            continue
        files = src.children(folder["id"])
        sheets = [f for f in files if f["mimeType"] == "application/vnd.google-apps.spreadsheet"]
        if len(sheets) != 1:
            report.errors.append(f"Thư mục «{cat['drive_folder']}» cần đúng 1 bảng tính sản phẩm, "
                                 f"hiện có {len(sheets)}.")
            continue
        items = parse_sheet(src.sheet_rows(sheets[0]), cat, sheets[0]["name"], report)
        for it in items:
            if it["code"] in seen_codes:
                report.errors.append(f"{it['_where']}: mã {it['code']} bị trùng với {seen_codes[it['code']]}.")
            seen_codes[it["code"]] = it["_where"]
        all_items[cat["slug"]] = items
        images_by_cat[cat["slug"]] = walk_images(src, folder["id"])

    if report.errors:
        return finish(report, changed=False)

    # ---- snapshots (visible items only)
    ITEMS_DIR.mkdir(parents=True, exist_ok=True)
    changed = False
    for cat in cats:
        rows = [it for it in all_items.get(cat["slug"], []) if it["status"] != "hidden"]
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=SNAPSHOT_COLUMNS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        path = ITEMS_DIR / f"{cat['slug']}.csv"
        if not path.exists() or path.read_text(encoding="utf-8") != buf.getvalue():
            path.write_text(buf.getvalue(), encoding="utf-8")
            changed = True
        hidden = sum(1 for it in all_items.get(cat["slug"], []) if it["status"] == "hidden")
        report.notes.append(f"{cat['category'].capitalize()}: {len(rows)} sản phẩm hiện trên web"
                            + (f", {hidden} đang Ẩn" if hidden else "") + ".")

    # ---- photos (only new or changed ones are downloaded)
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    wanted: dict[str, dict] = {}       # drive file id -> info
    per_code: dict[str, dict[int, dict]] = {}
    visible_codes = {it["code"] for its in all_items.values() for it in its if it["status"] != "hidden"}
    for cat in cats:
        prefix = cat["code_prefix"]
        for f in images_by_cat.get(cat["slug"], []):
            key = photo_key(f["name"], prefix)
            if not key:
                report.warnings.append(f"Ảnh «{f['name']}» trong thư mục {cat['drive_folder']} không bắt đầu bằng "
                                       f"mã {prefix}_0001, nên chưa dùng.")
                continue
            code, n = key
            if code not in visible_codes:
                continue  # hidden or not in the sheet yet: don't publish its photos
            prev = per_code.setdefault(code, {}).get(n)
            if prev:
                keep, drop = (f, prev) if f["modifiedTime"] > prev["modifiedTime"] else (prev, f)
                report.warnings.append(f"Có 2 ảnh cùng số {code} ảnh {n}: «{keep['name']}» và «{drop['name']}». "
                                       "Đang dùng ảnh mới hơn.")
                per_code[code][n] = keep
                wanted.pop(drop["id"], None)
                f = keep
            else:
                per_code[code][n] = f
            wanted[f["id"]] = {"name": f["name"], "code": code, "n": n,
                               "md5": f.get("md5Checksum") or f.get("modifiedTime")}

    todo = [fid for fid, info in wanted.items()
            if manifest.get(fid, {}).get("md5") != info["md5"]
            or not all((CACHE / manifest[fid][k]).exists() for k in SIZES)]
    removed = [fid for fid in manifest if fid not in wanted]

    def fetch(fid):
        info = wanted[fid]
        data = src.download({"id": fid})
        stem = f"{info['code'].lower()}-{info['n']:02d}-{hashlib.md5(data).hexdigest()[:8]}"
        return fid, make_sizes(data, stem)

    errors_photo = []
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for fut in cf.as_completed([pool.submit(fetch, fid) for fid in todo]):
            try:
                fid, out = fut.result()
            except Exception as e:  # unreadable image: report, keep going
                errors_photo.append(str(e))
                continue
            old = manifest.get(fid)
            if old:
                for k in SIZES:
                    if old.get(k) and old[k] != out[k]:
                        (CACHE / old[k]).unlink(missing_ok=True)
            manifest[fid] = {**wanted[fid], **out}
    for fid in removed:
        for k in SIZES:
            if manifest[fid].get(k):
                (CACHE / manifest[fid][k]).unlink(missing_ok=True)
        del manifest[fid]
    for e in errors_photo:
        report.warnings.append(f"Không đọc được một ảnh: {e}")

    index: dict[str, list] = {}
    for fid, info in manifest.items():
        index.setdefault(info["code"], []).append(info)
    for code in index:
        index[code] = [{k: p[k] for k in ("n", "sm", "lg", "w", "h")} for p in sorted(index[code], key=lambda p: p["n"])]
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
    new_index = json.dumps(index, ensure_ascii=False, indent=1, sort_keys=True)
    if not INDEX.exists() or INDEX.read_text() != new_index:
        INDEX.write_text(new_index)
        changed = True
    no_photo = sorted(visible_codes - set(index))
    if no_photo:
        report.warnings.append("Chưa có ảnh cho: " + ", ".join(no_photo) + ".")
    report.notes.append(f"Ảnh: {len(todo)} ảnh mới hoặc đã sửa, {len(removed)} ảnh đã xoá, "
                        f"{sum(len(v) for v in index.values())} ảnh đang dùng.")
    photos_hash = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()[:16]
    return finish(report, changed, photos_changed=bool(todo or removed), photos_hash=photos_hash)


def finish(report: Report, changed: bool, photos_changed: bool = False, photos_hash: str = "") -> int:
    lines = []
    if report.errors:
        lines.append("## ❌ Chưa cập nhật được sản phẩm")
        lines.append("Website vẫn giữ phiên bản cũ. Sửa các lỗi dưới đây rồi chờ lần cập nhật kế tiếp:")
        lines += [f"- {e}" for e in report.errors]
    else:
        lines.append("## ✅ Đã đọc xong dữ liệu từ Google Drive")
        lines += [f"- {n}" for n in report.notes]
    if report.warnings:
        lines.append("")
        lines.append("### Cần xem lại")
        lines += [f"- {w}" for w in report.warnings]
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"changed={'true' if changed else 'false'}\n")
            f.write(f"photos_changed={'true' if photos_changed else 'false'}\n")
            f.write(f"photos_hash={photos_hash}\n")
    return 1 if report.errors else 0


def run() -> int:
    try:
        return main()
    except Exception as e:  # network / permission problems: explain instead of a bare traceback
        response = getattr(e, "response", None)
        detail = ""
        if response is not None:
            try:
                detail = response.json().get("error", {}).get("message", "")
            except ValueError:
                detail = response.text[:300]
        report = Report(errors=[
            "Không đọc được Google Drive / Google Sheets: " + (detail or f"{type(e).__name__}: {e}"),
            "Kiểm tra: đã bật Google Drive API và Google Sheets API, đã chia sẻ thư mục juney_website "
            "cho email của tài khoản dịch vụ (quyền Người xem), và secret GOOGLE_SERVICE_ACCOUNT_KEY còn đúng.",
        ])
        return finish(report, changed=False)


if __name__ == "__main__":
    sys.exit(run())
