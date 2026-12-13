"""Marvel Tokon: Fighting Souls (MTFS) Dustloop raw /Data scrape to ODS.
Pulls MoveData-MTFS templates and main-page MTFS Move Card descriptions into
MTFS Frame Data.ods and bubbot/data/mtfs_move_images.py.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bubbot.utils.mediawiki_images import mediawiki_thumb_url  # noqa: E402
from scripts.generation_utils import normal_sheet_name, write_ods_sheets, write_python_constants  # noqa: E402
from scripts.scraper_utils import (  # noqa: E402
    DUSTLOOP_API,
    apply_heading_context,
    clean_wiki_text,
    dustloop_char_key,
    dustloop_page_url,
    extract_headings,
    extract_templates,
    fetch_text,
    file_url_for_name,
    normalize_move_cache_key,
    resolve_file_urls,
    split_mediawiki_files,
    split_note_lines as shared_split_note_lines,
    wiki_request,
)

DUSTLOOP_BASE = "https://www.dustloop.com/wiki"
IMAGE_THUMB_WIDTH = 300

MOVE_COLUMNS = [
    "char_key",
    "char_name",
    "source_page_title",
    "source_page_url",
    "section",
    "subsection",
    "moveType",
    "moveName",
    "numCmd",
    "simpleInput",
    "dmg",
    "dmgInit",
    "guardLevel",
    "level",
    "startup",
    "active",
    "recovery",
    "onBlock",
    "onHit",
    "onCH",
    "invuln",
    "prorate",
    "meterGain",
    "untechAmount",
    "extraInfo",
]


def char_key(display_name: str) -> str:
    return dustloop_char_key(display_name)


def page_url(page_title: str) -> str:
    return dustloop_page_url(page_title)


def compact_move_key(value: object) -> str:
    return normalize_move_cache_key(value)


def discover_characters(sleep_seconds: float = 0.05) -> list[tuple[str, str]]:
    pages: list[str] = []
    cont: dict[str, str] = {}
    while True:
        data = wiki_request(
            DUSTLOOP_API,
            {"action": "query", "list": "allpages", "apprefix": "MTFS/", "aplimit": "500", "format": "json", **cont},
            sleep_seconds=sleep_seconds,
        )
        for item in (data.get("query") or {}).get("allpages") or []:
            title = str(item.get("title") or "").strip()
            if title.endswith("/Data") and title.count("/") == 2:
                pages.append(title)
        if "continue" in data:
            cont = {k: str(v) for k, v in data["continue"].items()}
        else:
            break
    found: list[tuple[str, str]] = []
    for title in sorted(set(pages)):
        display = title.split("/", 2)[1].strip()
        if display:
            found.append((display, title))
    return found


def parse_main_page_notes(raw_text: str) -> dict[str, str]:
    """Map normalized input key -> strategy description from {{MTFS Move Card}} on the main page."""
    notes: dict[str, str] = {}
    for record in extract_templates(raw_text, {"mtfs move card"}):
        raw_inputs = str(record.params.get("input") or "").strip()
        raw_desc = str(record.params.get("description") or "").strip()
        if not raw_inputs or not raw_desc:
            continue
        cleaned_lines = []
        for line in clean_wiki_text(raw_desc).splitlines():
            stripped = line.strip()
            if not stripped or re.fullmatch(r"-{3,}", stripped):
                continue
            cleaned_lines.append(stripped)
        text = "\n".join(dict.fromkeys(cleaned_lines)).strip()
        if not text:
            continue
        inputs = [clean_wiki_text(part).strip() for part in raw_inputs.split(",") if clean_wiki_text(part).strip()]
        # Multi-input cards (like Link Attack) bundle several sub-moves; skip overwriting per-move
        # descriptions unless only one input is listed or no specific note exists yet.
        for item in inputs:
            key = compact_move_key(item)
            if key and (len(inputs) == 1 or key not in notes):
                notes[key] = text
    return notes


def row_from_template(
    display_name: str,
    data_page: str,
    record,
    main_notes: dict[str, str],
) -> tuple[dict[str, str], list[str], list[str], str]:
    params = record.params
    move_input = clean_wiki_text(params.get("input", "")) or clean_wiki_text(record.subsection)
    simple_input = clean_wiki_text(params.get("simpleinput", ""))
    move_name = clean_wiki_text(params.get("name", "")) or move_input
    note_parts: list[str] = []
    for field in ("notes",):
        note_parts.extend(shared_split_note_lines(params.get(field, "")))
    caption = clean_wiki_text(params.get("caption", ""))
    if caption and compact_move_key(caption) not in {compact_move_key(move_input), compact_move_key(move_name)}:
        note_parts.append(caption)
    strategy = main_notes.get(compact_move_key(move_input), "")
    if strategy:
        note_parts.append(strategy)
    extra_info = "\n".join(dict.fromkeys(part for part in note_parts if part)).strip()
    row = {
        "char_key": char_key(display_name),
        "char_name": display_name,
        "source_page_title": data_page,
        "source_page_url": page_url(data_page),
        "section": clean_wiki_text(record.section),
        "subsection": clean_wiki_text(record.subsection),
        "moveType": clean_wiki_text(params.get("type", "")),
        "moveName": move_name,
        "numCmd": move_input,
        "simpleInput": simple_input,
        "dmg": clean_wiki_text(params.get("damage", "")),
        "dmgInit": clean_wiki_text(params.get("damageinit", "")),
        "guardLevel": clean_wiki_text(params.get("guard", "")),
        "level": clean_wiki_text(params.get("level", "")),
        "startup": clean_wiki_text(params.get("startup", "")),
        "active": clean_wiki_text(params.get("active", "")),
        "recovery": clean_wiki_text(params.get("recovery", "")),
        "onBlock": clean_wiki_text(params.get("onblock", "")),
        "onHit": clean_wiki_text(params.get("onhit", "")),
        "onCH": clean_wiki_text(params.get("onch", "")),
        "invuln": clean_wiki_text(params.get("invuln", "")),
        "prorate": clean_wiki_text(params.get("prorate", "")),
        "meterGain": clean_wiki_text(params.get("metergain", "")),
        "untechAmount": clean_wiki_text(params.get("untechamount", "")),
        "extraInfo": extra_info,
    }
    return (
        row,
        split_mediawiki_files(params.get("images", "")),
        split_mediawiki_files(params.get("hitboxes", "")),
        extra_info,
    )


def parse_character(
    display_name: str,
    data_page: str,
    raw_text: str,
    main_notes: dict[str, str] | None = None,
) -> tuple[list[dict[str, str]], list[tuple[str, str, str, str]], dict[str, dict[str, str]]]:
    if raw_text.lstrip().upper().startswith("#REDIRECT"):
        return [], [], {}
    headings = extract_headings(raw_text)
    records = extract_templates(raw_text, {"movedata-mtfs"})
    apply_heading_context(records, headings)
    rows: list[dict[str, str]] = []
    media: list[tuple[str, str, str, str]] = []
    notes_cache: dict[str, dict[str, str]] = {}
    key = char_key(display_name)
    main_notes = main_notes or {}
    for record in records:
        row, images, hitboxes, notes = row_from_template(display_name, data_page, record, main_notes)
        if not row["numCmd"]:
            continue
        rows.append(row)
        move_key = compact_move_key(row["numCmd"])
        if notes:
            notes_cache.setdefault(key, {})[move_key] = notes
        for filename in images:
            media.append((key, move_key, "image", filename))
        for filename in hitboxes:
            media.append((key, move_key, "hitbox", filename))
    return rows, media, notes_cache


def fetch_existing_mtfs_files(sleep_seconds: float = 0.05) -> dict[str, tuple[str, str, int]]:
    """Return lowercase filename -> (canonical_name, direct_url, width) for uploaded MTFS files on Dustloop."""
    existing: dict[str, tuple[str, str, int]] = {}
    cont: dict[str, str] = {}
    while True:
        data = wiki_request(
            DUSTLOOP_API,
            {
                "action": "query",
                "list": "allimages",
                "aiprefix": "MTFS",
                "aiprop": "url|size",
                "ailimit": "500",
                "format": "json",
                **cont,
            },
            sleep_seconds=sleep_seconds,
        )
        for item in (data.get("query") or {}).get("allimages") or []:
            name = str(item.get("name") or "").strip()
            url = str(item.get("url") or "").strip()
            width = int(item.get("width") or 0)
            if name and url:
                existing[name.lower()] = (name, url, width)
                existing[name.replace("_", " ").lower()] = (name, url, width)
        if "continue" in data:
            cont = {k: str(v) for k, v in data["continue"].items()}
        else:
            break
    return existing


def verify_extra_files(filenames: list[str], sleep_seconds: float = 0.05) -> dict[str, tuple[str, str, int]]:
    """Verify non-MTFS-prefixed filenames via imageinfo without triggering thumbnail generation."""
    existing: dict[str, tuple[str, str, int]] = {}
    unique = list(dict.fromkeys(str(f or "").strip().replace("_", " ") for f in filenames if str(f or "").strip()))
    for index in range(0, len(unique), 50):
        batch = unique[index : index + 50]
        data = wiki_request(
            DUSTLOOP_API,
            {
                "action": "query",
                "titles": "|".join(f"File:{name}" for name in batch),
                "prop": "imageinfo",
                "iiprop": "url|size",
                "format": "json",
            },
            sleep_seconds=sleep_seconds,
        )
        for page in (data.get("query", {}).get("pages", {}) or {}).values():
            title = str(page.get("title", ""))
            if page.get("missing") or not title.startswith("File:"):
                continue
            info = (page.get("imageinfo") or [{}])[0]
            url = str(info.get("url") or "").strip()
            width = int(info.get("width") or 0)
            if not url:
                continue
            name = title.split(":", 1)[1].replace(" ", "_")
            existing[name.lower()] = (name, url, width)
            existing[name.replace("_", " ").lower()] = (name, url, width)
    return existing


def write_cache(
    path: Path,
    media: list[tuple[str, str, str, str]],
    notes_cache: dict[str, dict[str, str]],
    sleep_seconds: float,
    resolve_urls: bool = False,
) -> tuple[int, int, int]:
    existing = fetch_existing_mtfs_files(sleep_seconds=sleep_seconds)
    extra_names = [
        filename
        for _char, _move, _kind, filename in media
        if not filename.lower().startswith("mtfs")
    ]
    if extra_names:
        existing.update(verify_extra_files(extra_names, sleep_seconds=sleep_seconds))
    resolved = (
        resolve_file_urls(
            DUSTLOOP_API,
            [filename for _char, _move, _kind, filename in media if filename.lower() in existing or filename.replace("_", " ").lower() in existing],
            IMAGE_THUMB_WIDTH,
            sleep_seconds,
        )
        if resolve_urls
        else {}
    )
    image_cache: dict[str, dict[str, str]] = {}
    hitbox_cache: dict[str, dict[str, list[str]]] = {}
    for key, move_key, media_type, filename in media:
        info = existing.get(filename.lower()) or existing.get(filename.replace("_", " ").lower()) or existing.get(filename.replace(" ", "_").lower())
        if not info:
            continue
        canonical_name, direct_url, width = info
        if resolve_urls:
            url = file_url_for_name(resolved, canonical_name) or direct_url
        elif width > IMAGE_THUMB_WIDTH:
            url = mediawiki_thumb_url(DUSTLOOP_BASE, canonical_name, IMAGE_THUMB_WIDTH)
        else:
            url = direct_url
        if not url:
            continue
        if media_type == "image":
            image_cache.setdefault(key, {}).setdefault(move_key, url)
        elif media_type == "hitbox":
            links = hitbox_cache.setdefault(key, {}).setdefault(move_key, [])
            if url not in links:
                links.append(url)
    write_python_constants(
        path,
        {
            "MTFS_MOVE_IMAGE_URLS": image_cache,
            "MTFS_HITBOX_DATA": hitbox_cache,
            "MTFS_MOVE_NOTES": notes_cache,
        },
        "scrape_mtfs_dustloop.py",
    )
    return (
        sum(len(moves) for moves in image_cache.values()),
        sum(len(links) for moves in hitbox_cache.values() for links in moves.values()),
        sum(len(moves) for moves in notes_cache.values()),
    )


def build(
    output_workbook: Path,
    output_cache: Path,
    sleep_seconds: float,
    cache_dir: Path | None = None,
    refresh: bool = False,
    resolve_urls: bool = False,
) -> None:
    characters = discover_characters(sleep_seconds=sleep_seconds)
    if not characters:
        raise RuntimeError("No MTFS /Data pages discovered on Dustloop.")

    all_rows: list[dict[str, str]] = []
    all_media: list[tuple[str, str, str, str]] = []
    all_notes: dict[str, dict[str, str]] = {}
    kept_characters: list[str] = []

    for display_name, data_page in characters:
        base_page = data_page[: -len("/Data")]
        raw = fetch_text(data_page, sleep_seconds=sleep_seconds, cache_dir=cache_dir, refresh=refresh)
        try:
            main_raw = fetch_text(base_page, sleep_seconds=sleep_seconds, cache_dir=cache_dir, refresh=refresh)
            main_notes = parse_main_page_notes(main_raw)
        except Exception:
            main_notes = {}
        rows, media, notes = parse_character(display_name, data_page, raw, main_notes)
        if not rows:
            print(f"[mtfs] skipped {display_name}: no frame rows parsed", flush=True)
            continue
        kept_characters.append(display_name)
        all_rows.extend(rows)
        all_media.extend(media)
        for key, move_notes in notes.items():
            all_notes.setdefault(key, {}).update(move_notes)
        print(
            f"[mtfs] parsed {display_name}: {len(rows)} moves, {len(media)} media refs, {len(main_notes)} main notes",
            flush=True,
        )

    if not all_rows:
        raise RuntimeError("No MTFS rows were parsed.")

    sheets: dict[str, list[dict[str, str]]] = {"Moves": all_rows}
    for display_name in kept_characters:
        character_rows = [row for row in all_rows if row.get("char_name") == display_name]
        if character_rows:
            sheets[normal_sheet_name(display_name)] = character_rows
    write_ods_sheets(output_workbook, sheets, MOVE_COLUMNS)

    image_count, hitbox_count, notes_count = write_cache(
        output_cache, all_media, all_notes, sleep_seconds, resolve_urls=resolve_urls
    )
    print(f"[mtfs] wrote {output_workbook}: {len(all_rows)} rows across {len(kept_characters)} characters", flush=True)
    print(f"[mtfs] wrote {output_cache}: {image_count} images, {hitbox_count} hitboxes, {notes_count} notes", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Marvel Tokon (MTFS) frame data from Dustloop.")
    parser.add_argument("--output-workbook", default="MTFS Frame Data.ods")
    parser.add_argument("--output-cache", default="bubbot/data/mtfs_move_images.py")
    parser.add_argument("--cache-dir", default=".cache/mtfs_dustloop")
    parser.add_argument("--sleep", type=float, default=0.05)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--resolve-urls", action="store_true")
    args = parser.parse_args()
    build(
        Path(args.output_workbook),
        Path(args.output_cache),
        args.sleep,
        Path(args.cache_dir) if args.cache_dir else None,
        args.refresh,
        args.resolve_urls,
    )


if __name__ == "__main__":
    main()
