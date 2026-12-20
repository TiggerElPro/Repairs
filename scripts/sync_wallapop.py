#!/usr/bin/env python3
"""
Reusable Wallapop -> GitHub Console Repair Portfolio sync script.

Fetches published items and sold items (via public reviews) from the configured
Wallapop profile, filters for console / repair hardware listings, downloads all
full-resolution photos, creates numbered folders under repairs/, generates
README.md templates for NEW listings only, and appends new rows to the root
README.md summary table WITHOUT overwriting any existing edited files.

Usage:
    python scripts/sync_wallapop.py
    python scripts/sync_wallapop.py --dry-run
    python scripts/sync_wallapop.py --skip-reviews
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PROFILE_URL = "https://es.wallapop.com/user/letiggerm-98457574"
USER_ID = "xpzp3g42kl63"

ROOT_DIR = Path(__file__).resolve().parent.parent
REPAIRS_DIR = ROOT_DIR / "repairs"
MANIFEST_PATH = ROOT_DIR / "scripts" / "manifest.json"
ROOT_README_PATH = ROOT_DIR / "README.md"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    "X-DeviceOS": "0",
    "Connection": "close",
}

# Curated exact translations for known listings (Spanish -> clean English).
EXACT_TRANSLATIONS: dict[str, str] = {
    "Nintendo Switch Lite Rosa": "Nintendo Switch Lite Pink",
    "Joy-Con Nintendo Switch Verde y Rosa": "Nintendo Switch Joy-Con Green and Pink",
    "Nintendo DSi XL Azul Pack/Lote": "Nintendo DSi XL Blue Bundle",
    "Nintendo Switch 2 Negra + Juegos y Funda": "Nintendo Switch 2 Black + Games and Case",
    "Nintendo DS lite blanca": "Nintendo DS Lite White",
    "Nintendo 2DS Azul y Negro con cargador": "Nintendo 2DS Blue and Black with Charger",
    "Nintendo 2DS Mágica Azul y Negro con cargador": "Nintendo 2DS Blue and Black with Charger (Modded)",
    "Nintendo DSi Pokémon Blanco Granate Pack/Lote": "Nintendo DSi Pokemon White Burgundy Bundle",
    "Nintendo Switch Vulnerable Pack/Lote": "Nintendo Switch Unpatched Bundle",
    "Nintendo DS FAT Gris Pack/Lote": "Nintendo DS Original Gray Bundle",
    "Nintendo DSI XL roja granate Pack/Lote": "Nintendo DSi XL Burgundy Red Bundle",
    "Nintendo DS Lite Gris Plata Pack/Lote": "Nintendo DS Lite Silver Gray Bundle",
    "Nintendo DSi Blanca": "Nintendo DSi White",
    "Nintendo DSI con SD y cargador": "Nintendo DSi with SD Card and Charger",
    "Nintendo DSi XL Granate Rojo Pack/Lote": "Nintendo DSi XL Burgundy Red Bundle",
    "Nintendo DS FAT Negra Pack/Lote": "Nintendo DS Original Black Bundle",
    "Pantalla PSP 2000 y batería": "PSP 2000 Screen and Battery",
    "Nintendo DS Lite Roja Mario Edición Especial Pack": "Nintendo DS Lite Red Mario Special Edition Bundle",
    "Nintendo 2DS placa base no encienden pantallas": "Nintendo 2DS Motherboard (Screens Not Turning On)",
    "Nintendo 2DS Azul Pack/Lote": "Nintendo 2DS Blue Bundle",
    "Nintendo DS Lite Blanca Pack/Lote": "Nintendo DS Lite White Bundle",
    "Nintendo DS FAT Plateada Pack/Lote": "Nintendo DS Original Silver Bundle",
    "Nintendo DS Lite Gris": "Nintendo DS Lite Gray",
    "Nintendo DS FAT Azul Pack Lote con tarjeta": "Nintendo DS Original Blue Bundle with Card",
    "Consola WiWi": "WiWi Console",
    "Consola Nintendo DS FAT Azul metálico": "Nintendo DS Original Metallic Blue Console",
    "Nintendo DSi Roja/Granate original juego sd funda": "Nintendo DSi Red/Burgundy Original with Game, SD and Case",
}

# Token fallback dictionary for translating future Spanish console titles.
TOKEN_MAP: list[tuple[str, str]] = [
    ("Edición Especial", "Special Edition"),
    ("placa base no encienden pantallas", "Motherboard (Screens Not Turning On)"),
    ("placa base", "Motherboard"),
    ("Azul metálico", "Metallic Blue"),
    ("Pack/Lote", "Bundle"),
    ("Pack Lote", "Bundle"),
    ("con cargador", "with Charger"),
    ("con tarjeta", "with Card"),
    ("y batería", "and Battery"),
    ("y Funda", "and Case"),
    ("y juegos", "and Games"),
    ("Juegos", "Games"),
    ("juego", "Game"),
    ("Funda", "Case"),
    ("funda", "Case"),
    ("Pantalla", "Screen"),
    ("pantalla", "Screen"),
    ("Consola", "Console"),
    ("consola", "Console"),
    ("cargador", "Charger"),
    ("Vulnerable", "Unpatched"),
    ("Mágica", "Modded"),
    ("Granate", "Burgundy"),
    ("granate", "Burgundy"),
    ("Blanca", "White"),
    ("blanca", "White"),
    ("Blanco", "White"),
    ("blanco", "White"),
    ("Negra", "Black"),
    ("negra", "Black"),
    ("Negro", "Black"),
    ("negro", "Black"),
    ("Verde", "Green"),
    ("Rosa", "Pink"),
    ("Roja", "Red"),
    ("roja", "Red"),
    ("Rojo", "Red"),
    ("Azul", "Blue"),
    ("azul", "Blue"),
    ("Gris", "Gray"),
    ("gris", "Gray"),
    ("Plata", "Silver"),
    ("Plateada", "Silver"),
    ("original", "Original"),
    ("Pack", "Bundle"),
    ("FAT", "Original"),
    ("DSI", "DSi"),
    ("lite", "Lite"),
    ("con", "with"),
    ("y", "and"),
]

CONSOLE_KEYWORDS = (
    "nintendo",
    "switch",
    "joy-con",
    "joycon",
    "dsi",
    "ds ",
    "ds\t",
    "2ds",
    "3ds",
    "game boy",
    "gameboy",
    "gba",
    "gbc",
    "gamecube",
    "wii",
    "psp",
    "ps vita",
    "psvita",
    "playstation",
    "ps1",
    "ps2",
    "ps3",
    "ps4",
    "ps5",
    "xbox",
    "sega",
    "dreamcast",
    "megadrive",
    "steam deck",
    "consola",
    "console",
    "wiwi",
)

# Standalone games / non-console items to exclude even if they mention "Nintendo".
EXCLUDE_KEYWORDS = (
    "mario party",
    "mario kart",
    "super mario 64",
    "mario 64",
    "zelda",
    "fifa",
    "call of duty",
    "xiaomi",
    "redmi",
    "iphone",
    "apple watch",
    "samsung",
    "elephone",
    "libro",
    "book",
    "student's",
    "máquina de coser",
    "maquina de coser",
)


def is_console_listing(title: str, category_id: int | None = None) -> bool:
    """Return True if the listing appears to be a console or console hardware item."""
    t = f" {title.lower().strip()} "
    # Exclude phones/watches/non-console items explicitly
    if any(ex in t for ex in (
        "xiaomi", "redmi", "apple watch", "iphone", "elephone",
        "libro", "book", "student's", "máquina de coser", "maquina de coser",
    )):
        return False
    # Exclude standalone games (keep console special editions or bundles with "+ juegos")
    if any(ex in t for ex in ("mario party", "mario kart", "super mario 64", "mario 64", "zelda", "fifa", "call of duty")):
        return False
    return any(k in t for k in CONSOLE_KEYWORDS)


def translate_title(title: str) -> str:
    """Translate a Spanish Wallapop title cleanly into English."""
    clean = " ".join(title.strip().split())
    if clean in EXACT_TRANSLATIONS:
        return EXACT_TRANSLATIONS[clean]
    result = clean
    for es, en in TOKEN_MAP:
        result = re.sub(rf"\b{re.escape(es)}\b", en, result)
    return " ".join(result.split())


def slugify(text: str) -> str:
    """Create a clean lowercase ASCII URL-safe folder slug."""
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    norm = norm.lower()
    norm = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    return norm or "console"


def http_get_json(url: str, retries: int = 3, timeout: int = 25) -> tuple[Any, dict[str, str]]:
    """Perform a GET request returning parsed JSON and response headers."""
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data, dict(resp.headers)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            last_err = e
            print(f"  [retry {attempt}/{retries}] HTTP {e.code} on {url}", flush=True)
            time.sleep(1.0 * attempt)
        except Exception as e:
            last_err = e
            print(f"  [retry {attempt}/{retries}] {e} on {url}", flush=True)
            time.sleep(1.0 * attempt)
    raise RuntimeError(f"Failed GET {url}: {last_err}")


def download_file(url: str, dest: Path, retries: int = 3) -> bool:
    """Download a binary file (photo) to dest."""
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": HEADERS["User-Agent"],
                    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                    "Connection": "close",
                },
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                content = resp.read()
            if content:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(content)
                return True
        except Exception as e:
            print(f"  [photo retry {attempt}/{retries}] {e} ({url})", flush=True)
            time.sleep(1.0 * attempt)
    return False


def pick_best_image_url(img: dict[str, Any]) -> str | None:
    """Choose the highest-resolution URL available in a Wallapop image object."""
    if not isinstance(img, dict):
        return None
    # Wallapop's `urls` dict (on /items/{id}) uses `big`/`medium`/`small`.
    urls = img.get("urls")
    if isinstance(urls, dict):
        for key in ("big", "original", "xlarge", "large", "medium", "small"):
            val = urls.get(key)
            if isinstance(val, str) and val.startswith("http"):
                return val
    # Top-level keys (on /users/{id}/items and /reviews)
    for key in ("xlarge", "original", "big", "large", "medium", "small"):
        val = img.get(key)
        if isinstance(val, str) and val.startswith("http"):
            return val
    return None


def fetch_published_items(user_id: str) -> list[dict[str, Any]]:
    """Fetch currently published listings for the user."""
    url = f"https://api.wallapop.com/api/v3/users/{user_id}/items"
    data, _ = http_get_json(url)
    items = data.get("data", []) if isinstance(data, dict) else []
    results = []
    for it in items:
        results.append(
            {
                "id": it.get("id"),
                "title": it.get("title", ""),
                "category_id": it.get("category_id"),
                "status": "active",
                "images": it.get("images") or [],
            }
        )
    return results


def fetch_sold_items_from_reviews(user_id: str) -> list[dict[str, Any]]:
    """Paginate through public reviews to discover sold listings."""
    seen: set[str] = set()
    sold: list[dict[str, Any]] = []
    init: str | None = None
    page = 1
    while True:
        url = f"https://api.wallapop.com/api/v3/users/{user_id}/reviews"
        if init is not None:
            url += f"?init={init}"
        data, headers = http_get_json(url)
        next_page = headers.get("X-NextPage") or headers.get("x-nextpage")
        print(f"  Reviews page {page} (init={init}): {len(data)} entries, X-NextPage={next_page}", flush=True)
        if not data:
            break
        for rv in data:
            if rv.get("type") != "sell":
                continue
            it = rv.get("item") or {}
            iid = it.get("id")
            if not iid or iid in seen:
                continue
            seen.add(iid)
            images = []
            if isinstance(it.get("image"), dict):
                images.append(it["image"])
            sold.append(
                {
                    "id": iid,
                    "title": it.get("title", ""),
                    "category_id": it.get("category_id"),
                    "status": "sold",
                    "images": images,
                }
            )
        if not next_page or str(next_page) in ("0", str(init)):
            break
        init = str(next_page)
        page += 1
        time.sleep(0.2)
    return sold


def fetch_item_photos(item: dict[str, Any]) -> list[str]:
    """Fetch full-resolution gallery URLs for an item, falling back to listing image."""
    iid = item["id"]
    urls: list[str] = []
    # Try full item detail endpoint first (works for both active and sold items!)
    try:
        detail, _ = http_get_json(f"https://api.wallapop.com/api/v3/items/{iid}", retries=2, timeout=20)
        for img in detail.get("images") or []:
            u = pick_best_image_url(img)
            if u and u not in urls:
                urls.append(u)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            print(f"  [warn] item detail HTTP {e.code} for {iid}, using fallback images", flush=True)
    except Exception as e:
        print(f"  [warn] item detail failed for {iid}: {e}, using fallback images", flush=True)

    # Fallback to images already present on the listing/review payload
    if not urls:
        for img in item.get("images") or []:
            u = pick_best_image_url(img)
            if u and u not in urls:
                urls.append(u)
    return urls


def load_manifest() -> dict[str, Any]:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"profile_url": PROFILE_URL, "user_id": USER_ID, "items": {}}


def save_manifest(manifest: dict[str, Any]) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def next_repair_number() -> int:
    max_num = 0
    if REPAIRS_DIR.exists():
        for entry in REPAIRS_DIR.iterdir():
            if entry.is_dir():
                m = re.match(r"^(\d{3})-", entry.name)
                if m:
                    max_num = max(max_num, int(m.group(1)))
    return max_num + 1


def build_repair_readme(num_str: str, en_title: str, photo_filenames: list[str]) -> str:
    photo_lines = "\n".join(
        f"![Photo {idx}](./photos/{fname})" for idx, fname in enumerate(photo_filenames, 1)
    )
    if not photo_lines:
        photo_lines = "<!-- No photos available for this listing -->"
    return (
        f"# Repair #{num_str} - {en_title}\n\n"
        "## Problem\n"
        "<!-- Write the initial issue or symptoms here -->\n\n"
        "## Repair Explanation\n"
        "<!-- Write the diagnosis, repair steps, and replaced parts here -->\n\n"
        "## Photos\n"
        f"{photo_lines}\n"
    )


def append_rows_to_root_readme(new_rows: list[tuple[str, str, str]]) -> None:
    """Append new table rows to the root README.md without altering existing rows."""
    if not new_rows or not ROOT_README_PATH.exists():
        return
    content = ROOT_README_PATH.read_text(encoding="utf-8")
    addition = "".join(
        f"| {num_str} | {en_title} | Pending notes | [View](./repairs/{folder}/README.md) |\n"
        for num_str, en_title, folder in new_rows
    )
    marker = "<!-- NEW_REPAIRS_HERE -->"
    if marker in content:
        content = content.replace(marker, addition + marker, 1)
    else:
        if not content.endswith("\n"):
            content += "\n"
        content += addition
    ROOT_README_PATH.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync console listings from Wallapop into repairs/.")
    parser.add_argument("--dry-run", action="store_true", help="List items without downloading or writing files.")
    parser.add_argument("--skip-reviews", action="store_true", help="Only fetch currently active published listings.")
    args = parser.parse_args()

    manifest = load_manifest()
    known_ids: dict[str, Any] = manifest.setdefault("items", {})

    print(f"Fetching active listings for user {USER_ID}...", flush=True)
    candidates = fetch_published_items(USER_ID)
    print(f"  Found {len(candidates)} active listing(s).", flush=True)

    if not args.skip_reviews:
        print("Fetching sold listings from public reviews...", flush=True)
        sold = fetch_sold_items_from_reviews(USER_ID)
        print(f"  Found {len(sold)} unique sold listing(s) in reviews.", flush=True)
        seen_ids = {c["id"] for c in candidates}
        for s in sold:
            if s["id"] not in seen_ids:
                candidates.append(s)
                seen_ids.add(s["id"])

    console_items = [c for c in candidates if c.get("id") and is_console_listing(c["title"], c.get("category_id"))]
    print(f"\nMatched {len(console_items)} console/repair listing(s).", flush=True)

    new_items = [c for c in console_items if c["id"] not in known_ids]
    print(f"New listing(s) to add: {len(new_items)} (skipping {len(console_items) - len(new_items)} already synced).", flush=True)

    if not new_items:
        print("Nothing new to sync. Existing folders and READMEs left untouched.")
        return 0

    if args.dry_run:
        next_num = next_repair_number()
        for offset, it in enumerate(new_items):
            num_str = f"{next_num + offset:03d}"
            en_title = translate_title(it["title"])
            slug = slugify(en_title)
            print(f"  [DRY-RUN] {num_str}-{slug} | {it['status']} | {it['title']} -> {en_title}")
        return 0

    REPAIRS_DIR.mkdir(parents=True, exist_ok=True)
    next_num = next_repair_number()
    new_readme_rows: list[tuple[str, str, str]] = []

    for it in new_items:
        iid = it["id"]
        num_str = f"{next_num:03d}"
        en_title = translate_title(it["title"])
        slug = slugify(en_title)
        folder_name = f"{num_str}-{slug}"
        repair_dir = REPAIRS_DIR / folder_name
        photos_dir = repair_dir / "photos"
        readme_path = repair_dir / "README.md"

        print(f"\n[{num_str}] {en_title} ({it['status']}, id={iid})", flush=True)
        photo_urls = fetch_item_photos(it)
        print(f"  Found {len(photo_urls)} photo(s).", flush=True)

        downloaded: list[str] = []
        photos_dir.mkdir(parents=True, exist_ok=True)
        for idx, purl in enumerate(photo_urls, 1):
            fname = f"photo-{idx}.jpg"
            dest = photos_dir / fname
            if download_file(purl, dest):
                downloaded.append(fname)
            else:
                print(f"  [warn] failed to download photo {idx}: {purl}", flush=True)
        print(f"  Downloaded {len(downloaded)}/{len(photo_urls)} photo(s).", flush=True)

        # Never overwrite an existing README.md
        if not readme_path.exists():
            readme_path.write_text(build_repair_readme(num_str, en_title, downloaded), encoding="utf-8")

        known_ids[iid] = {
            "number": num_str,
            "folder": folder_name,
            "title_es": it["title"],
            "title_en": en_title,
            "wallapop_status": it["status"],
            "photo_count": len(downloaded),
        }
        new_readme_rows.append((num_str, en_title, folder_name))
        next_num += 1
        save_manifest(manifest)

    append_rows_to_root_readme(new_readme_rows)
    print(f"\nDone! Added {len(new_readme_rows)} new repair folder(s).", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
