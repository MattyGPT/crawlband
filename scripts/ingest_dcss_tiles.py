#!/usr/bin/env python3
"""
CrawlBand DCSS 0.35.0 CC0 32x32 Tile Ingestion & 100% Mapping Generator.

Reproducibly fetches crawl/crawl@0.35.0 (rltiles/) and crawl/tiles (CC0 audit
exclusion list), strictly excludes every tile listed in
TILES_UNDER_UNKNOWN_LICENSE.md, packs 5 crisp 32x32 RGBA PNG atlases into
lib/xtra/dcss32/, and generates 100%-coverage mappings in
lib/pref/tiles-dcss32.prf.

Requires: python3, git, ImageMagick (magick or convert).
"""

import argparse
import collections
import datetime
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

CRAWL_REPO = "https://github.com/crawl/crawl.git"
CRAWL_TAG = "0.35.0"
TILES_REPO = "https://github.com/crawl/tiles.git"
TILE_SIZE = 32
ATLAS_COLS = 32

# Angband G:char:attr color codes -> RGB hex tint (only applied when tinting helps)
ATTR_TINT = {
    "d": "707070",  # TERM_DARK
    "w": "FFFFFF",  # TERM_WHITE
    "s": "B8C0C8",  # TERM_SLATE
    "o": "FF9E44",  # TERM_ORANGE
    "r": "E84A4A",  # TERM_RED
    "g": "4CC460",  # TERM_GREEN
    "b": "5894FF",  # TERM_BLUE
    "u": "C48E5A",  # TERM_UMBER
    "D": "8E96A0",  # TERM_L_DARK
    "W": "DCE4EC",  # TERM_L_WHITE
    "v": "C874F0",  # TERM_VIOLET
    "y": "FFE052",  # TERM_YELLOW
    "R": "FF7676",  # TERM_L_RED
    "G": "7CF088",  # TERM_L_GREEN
    "B": "7CE0FF",  # TERM_L_BLUE
    "U": "E2B888",  # TERM_L_UMBER
}


def slugify(text):
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s or "tile"


STOP_WORDS = {
    "the", "of", "and", "a", "an", "in", "on", "to", "for", "from", "with", "s",
    "master", "greater", "lesser", "grand", "high", "low", "big", "small", "minor",
    "major", "elder", "young", "baby", "mature", "ancient", "old", "new", "royal",
    "king", "queen", "lord", "lady", "prince", "princess", "captain", "guard",
    "warrior", "mage", "priest", "shaman", "archer", "knight", "champion",
}


def tokenize(text, drop_stop=True):
    cleaned = text.replace("&", " ").replace("~", " ").replace("'", "")
    toks = [t for t in re.split(r"[^a-z0-9]+", cleaned.lower()) if t]
    if drop_stop:
        filtered = [t for t in toks if t not in STOP_WORDS and len(t) > 1]
        return filtered or toks
    return toks


def find_magick():
    for cmd in ("magick", "convert"):
        path = shutil.which(cmd)
        if path:
            return path
    raise RuntimeError("ImageMagick ('magick' or 'convert') is required to decode/normalize PNGs.")


def encode_rgba_png(width, height, rgba_bytes):
    """Pure-Python 8-bit RGBA (color-type=6) PNG encoder."""
    assert len(rgba_bytes) == width * height * 4

    def chunk(ctype, data):
        body = ctype + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    stride = width * 4
    raw = bytearray((stride + 1) * height)
    for y in range(height):
        raw[y * (stride + 1)] = 0  # Filter type 0 (None)
        src_off = y * stride
        dst_off = y * (stride + 1) + 1
        raw[dst_off : dst_off + stride] = rgba_bytes[src_off : src_off + stride]

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    compressed = zlib.compress(bytes(raw), level=9)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")


def decode_tiles_to_rgba(magick_bin, paths):
    """Batch-decode PNG files to exact 32x32 RGBA byte buffers using ImageMagick."""
    tile_bytes = TILE_SIZE * TILE_SIZE * 4
    result = []
    batch_size = 80
    for i in range(0, len(paths), batch_size):
        batch = paths[i : i + batch_size]
        cmd = [
            magick_bin,
            *batch,
            "-alpha", "on",
            "-resize", f"{TILE_SIZE}x{TILE_SIZE}>",
            "-background", "none",
            "-gravity", "center",
            "-extent", f"{TILE_SIZE}x{TILE_SIZE}",
            "-depth", "8",
            "rgba:-",
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        raw = proc.stdout
        expected = len(batch) * tile_bytes
        if len(raw) != expected:
            raise RuntimeError(
                f"ImageMagick RGBA size mismatch: got {len(raw)}, expected {expected} for batch starting at {batch[0]}"
            )
        for j in range(len(batch)):
            result.append(raw[j * tile_bytes : (j + 1) * tile_bytes])
    return result


def build_atlas(magick_bin, out_png, entries, cols=ATLAS_COLS):
    """
    entries: list of (key, abs_src_path)
    Returns: (width, height, cols, rows, [(key, col, row), ...])
    """
    n = len(entries)
    if n == 0:
        raise RuntimeError(f"Empty atlas entries for {out_png}")
    actual_cols = min(cols, n)
    rows = math.ceil(n / actual_cols)
    width = actual_cols * TILE_SIZE
    height = rows * TILE_SIZE

    paths = [p for _, p in entries]
    decoded = decode_tiles_to_rgba(magick_bin, paths)
    canvas = bytearray(width * height * 4)
    placed = []
    for idx, (key, _) in enumerate(entries):
        col = idx % actual_cols
        row = idx // actual_cols
        placed.append((key, col, row))
        tile = decoded[idx]
        x0 = col * TILE_SIZE
        y0 = row * TILE_SIZE
        for ty in range(TILE_SIZE):
            src_off = ty * TILE_SIZE * 4
            dst_off = ((y0 + ty) * width + x0) * 4
            canvas[dst_off : dst_off + TILE_SIZE * 4] = tile[src_off : src_off + TILE_SIZE * 4]

    png_bytes = encode_rgba_png(width, height, canvas)
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    with open(out_png, "wb") as f:
        f.write(png_bytes)
    return width, height, actual_cols, rows, placed


def load_unknown_license_set(tiles_dir):
    md_path = os.path.join(tiles_dir, "TILES_UNDER_UNKNOWN_LICENSE.md")
    if not os.path.isfile(md_path):
        raise FileNotFoundError(f"Missing {md_path}")
    unknown = set()
    with open(md_path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if s.startswith("- "):
                unknown.add(s[2:].strip())
    return unknown


def scan_rltiles(rltiles_dir, unknown_set):
    """Scan all active PNGs in rltiles/, strictly filtering out UNUSED/ and unknown-license files."""
    total_scanned = 0
    excluded_files = []
    safe_files = {}  # rel_path -> abs_path
    for dp, _, fns in os.walk(rltiles_dir):
        rel_dp = os.path.relpath(dp, rltiles_dir)
        parts = rel_dp.split(os.sep)
        if "UNUSED" in parts:
            continue
        for fn in sorted(fns):
            if not fn.endswith(".png"):
                continue
            total_scanned += 1
            rel = os.path.join(rel_dp, fn).replace("\\", "/")
            if fn in unknown_set:
                excluded_files.append(rel)
                continue
            safe_files[rel] = os.path.join(dp, fn)
    return total_scanned, sorted(excluded_files), safe_files


def pick_existing(safe_files, candidates, fallback=None):
    for c in candidates:
        if c in safe_files:
            return c
    if fallback and fallback in safe_files:
        return fallback
    raise KeyError(f"None of candidate CC0 tiles found: {candidates}")


def parse_edit_file(path, mode):
    """Parse CrawlBand lib/edit/*.txt (f_info, k_info, r_info, d_info)."""
    records = []
    cur = None
    auto_id = 0
    with open(path, "r", encoding="latin-1") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            if line.startswith("N:"):
                parts = line.split(":")
                if parts[1] == "*":
                    auto_id += 1
                    rid = auto_id
                else:
                    rid = int(parts[1])
                    auto_id = rid
                name = parts[2] if len(parts) > 2 else ""
                cur = {
                    "id": rid,
                    "name": name,
                    "d_char": " ",
                    "d_attr": "w",
                    "tval": None,
                    "sval": None,
                    "flags": set(),
                }
                records.append(cur)
            elif cur is None:
                continue
            elif line.startswith("G:"):
                parts = line.split(":")
                if len(parts) >= 3:
                    cur["d_char"] = parts[1]
                    cur["d_attr"] = parts[2]
            elif mode == "k" and line.startswith("I:"):
                parts = line.split(":")
                if len(parts) >= 3:
                    cur["tval"] = int(parts[1])
                    cur["sval"] = int(parts[2])
            elif line.startswith("F:"):
                for tok in line[2:].split("|"):
                    tok = tok.strip()
                    if tok:
                        cur["flags"].add(tok)
    return records


def parse_races(defines_h):
    races = []
    pat = re.compile(r"^#define\s+(RACE_[A-Z0-9_]+)\s+(\d+)\b")
    with open(defines_h, "r", encoding="latin-1") as f:
        for line in f:
            m = pat.match(line.strip())
            if m:
                name, rid = m.group(1), int(m.group(2))
                if not name.startswith("RACE_IS_") and not name.startswith("RACE_NO_") and name not in ("RACE_DEMI_TALENT", "RACE_NIGHT_START", "RACE_EATS_DEVICES"):
                    races.append((rid, name))
    races.sort()
    return races


def curate_dngn_atlas(safe_files):
    """Curate rich 32x32 terrain, door, stair, shop, trap, water, lava, tree, and branch tiles."""
    named = {
        # Core floors & wilderness
        "dngn/floor_stone": ["dngn/floor/rect_gray0.png", "dngn/floor/depthstone_floor0.png"],
        "dngn/floor_cobble": ["dngn/floor/cobble_blood1.png", "dngn/floor/rect_gray1.png"],
        "dngn/floor_depthstone": ["dngn/floor/depthstone_floor0.png", "dngn/floor/rect_gray0.png"],
        "dngn/floor_dirt": ["dngn/floor/dirt_full.png", "dngn/floor/pebble_brown0.png"],
        "dngn/floor_pebble": ["dngn/floor/pebble_brown0.png", "dngn/floor/dirt_full.png"],
        "dngn/floor_grass": ["dngn/floor/grass/grass-dark0.png", "dngn/floor/necropolis_grass_1.png"],
        "dngn/floor_flower": ["dngn/floor/grass/grass-dark_flowers0.png", "dngn/vaults/flower_pot_1.png"],
        "dngn/floor_swamp": ["dngn/floor/swamp0.png", "dngn/floor/bog_green0.png"],
        "dngn/floor_bog": ["dngn/floor/bog_green0.png", "dngn/floor/swamp0.png"],
        "dngn/floor_ice": ["dngn/floor/frozen0.png", "dngn/floor/crystal0.png"],
        "dngn/floor_snow": ["dngn/floor/frozen1.png", "dngn/floor/frozen0.png"],
        "dngn/floor_slush": ["dngn/floor/frozen2.png", "dngn/floor/frozen0.png"],
        "dngn/floor_crystal": ["dngn/floor/crystal0.png", "dngn/floor/frozen0.png"],
        "dngn/floor_crypt": ["dngn/floor/crypt0.png", "dngn/floor/rect_gray0.png"],
        "dngn/floor_limestone": ["dngn/floor/limestone0.png", "dngn/floor/rect_gray0.png"],
        "dngn/floor_marble": ["dngn/floor/limestone1.png", "dngn/floor/limestone0.png"],
        "dngn/floor_acid": ["dngn/floor/acidic_floor0.png", "dngn/floor/bog_green0.png"],
        "dngn/floor_cobalt": ["dngn/floor/black_cobalt01.png", "dngn/floor/rect_gray0.png"],
        "dngn/floor_blade": ["dngn/floor/blade_floor0.png", "dngn/floor/rect_gray0.png"],
        "dngn/floor_bmaus": ["dngn/floor/bmaus_floor0.png", "dngn/floor/crypt0.png"],
        "dngn/floor_rune": ["dngn/floor/runelight0.png", "dngn/floor/pedestal_full.png"],
        "dngn/floor_pedestal": ["dngn/floor/pedestal_full.png", "dngn/floor/runelight0.png"],
        "dngn/floor_glass": ["dngn/floor/crystal0.png", "dngn/floor/frozen0.png"],
        "dngn/floor_void": ["dngn/floor/mystic_chasm0.png", "dngn/floor/black_cobalt01.png"],
        # Core & branch walls
        "dngn/wall_granite": ["dngn/wall/brick_gray0.png", "dngn/wall/stone_gray0.png"],
        "dngn/wall_stone": ["dngn/wall/stone_gray0.png", "dngn/wall/brick_gray0.png"],
        "dngn/wall_dark": ["dngn/wall/brick_dark_1_0.png", "dngn/wall/stone_gray0.png"],
        "dngn/wall_perm": ["dngn/wall/vault0.png", "dngn/wall/silver_wall.png"],
        "dngn/wall_vault": ["dngn/wall/vault_stone00.png", "dngn/wall/vault0.png"],
        "dngn/wall_silver": ["dngn/wall/silver_wall.png", "dngn/wall/vault0.png"],
        "dngn/wall_magma": ["dngn/wall/volcanic_wall0.png", "dngn/wall/hell01.png"],
        "dngn/wall_quartz": ["dngn/wall/crystal_wall00.png", "dngn/wall/marble_wall1.png"],
        "dngn/wall_vein_gold": ["dngn/wall/pebble_red0.png", "dngn/wall/volcanic_wall0.png"],
        "dngn/wall_hell": ["dngn/wall/hell01.png", "dngn/wall/volcanic_wall0.png"],
        "dngn/wall_ice": ["dngn/wall/ice_block0.png", "dngn/wall/crystal_wall00.png"],
        "dngn/wall_crystal": ["dngn/wall/crystal_wall00.png", "dngn/wall/ice_block0.png"],
        "dngn/wall_marble": ["dngn/wall/marble_wall1.png", "dngn/wall/stone_gray0.png"],
        "dngn/wall_lair": ["dngn/wall/lair0.png", "dngn/wall/brick_brown-vines0.png"],
        "dngn/wall_orc": ["dngn/wall/orc0.png", "dngn/wall/brick_gray0.png"],
        "dngn/wall_slime": ["dngn/wall/slime0.png", "dngn/wall/lair0.png"],
        "dngn/wall_spider": ["dngn/wall/spider00.png", "dngn/wall/lair0.png"],
        "dngn/wall_snake": ["dngn/wall/snake0.png", "dngn/wall/lair0.png"],
        "dngn/wall_tomb": ["dngn/wall/tomb0.png", "dngn/wall/sandstone_wall0.png"],
        "dngn/wall_catacomb": ["dngn/wall/catacombs0.png", "dngn/wall/crypt-metal0.png"],
        "dngn/wall_crypt": ["dngn/wall/crypt-metal0.png", "dngn/wall/catacombs0.png"],
        "dngn/wall_sandstone": ["dngn/wall/sandstone_wall0.png", "dngn/wall/tomb0.png"],
        "dngn/wall_abyss": ["dngn/wall/wall_stone_abyss_a0.png", "dngn/wall/cobalt_rock1.png"],
        "dngn/wall_cobalt": ["dngn/wall/cobalt_rock1.png", "dngn/wall/stone_gray0.png"],
        "dngn/wall_vines": ["dngn/wall/brick_brown-vines0.png", "dngn/wall/lair0.png"],
        "dngn/wall_gulch": ["dngn/wall/gulch_rock0.png", "dngn/wall/lair0.png"],
        "dngn/wall_mountain": ["dngn/wall/cobalt_rock2.png", "dngn/wall/stone_gray0.png"],
        "dngn/rubble": ["dngn/wall/gulch_rock0.png", "dngn/wall/lair1.png"],
        # Doors & curtains
        "dngn/door_closed": ["dngn/doors/closed_door.png"],
        "dngn/door_open": ["dngn/doors/open_door.png"],
        "dngn/door_broken": ["dngn/doors/broken_door.png"],
        "dngn/door_locked": ["dngn/doors/closed_door_crypt.png", "dngn/doors/closed_door.png"],
        "dngn/door_glass_closed": ["dngn/doors/closed_clear_door.png", "dngn/doors/closed_door.png"],
        "dngn/door_glass_open": ["dngn/doors/open_clear_door.png", "dngn/doors/open_door.png"],
        "dngn/door_glass_broken": ["dngn/doors/broken_clear_door.png", "dngn/doors/broken_door.png"],
        "dngn/gate_closed": ["dngn/doors/gate_closed_middle.png", "dngn/doors/closed_door.png"],
        "dngn/gate_open": ["dngn/doors/gate_open_middle.png", "dngn/doors/open_door.png"],
        # Stairs & portals
        "dngn/stair_up": ["dngn/gateways/stone_stairs_up.png"],
        "dngn/stair_down": ["dngn/gateways/stone_stairs_down.png"],
        "dngn/shaft_up": ["dngn/gateways/escape_hatch_up.png", "dngn/gateways/metal_stairs_up.png"],
        "dngn/shaft_down": ["dngn/gateways/escape_hatch_down.png", "dngn/gateways/metal_stairs_down.png"],
        "dngn/portal_quest": ["dngn/gateways/bazaar_portal.png", "dngn/gateways/enter_depths.png"],
        "dngn/portal_dungeon": ["dngn/gateways/enter_depths.png", "dngn/gateways/enter_lair.png"],
        "dngn/portal_town": ["dngn/gateways/bailey_portal.png", "dngn/gateways/enter_elf.png"],
        "dngn/portal_arena": ["dngn/gateways/enter_orc.png", "dngn/gateways/bazaar_portal.png"],
        # Water, lava, swamp, waste
        "dngn/water_shallow": ["dngn/water/shallow_water.png", "dngn/water/shallow_water2.png"],
        "dngn/water_deep": ["dngn/water/deep_water.png", "dngn/water/deep_water2.png"],
        "dngn/water_murky": ["dngn/water/deep_water_murky.png", "dngn/water/toxic_bog1.png"],
        "dngn/lava_shallow": ["dngn/floor/lava00.png"],
        "dngn/lava_deep": ["dngn/floor/lava01.png", "dngn/floor/lava00.png"],
        "dngn/waste_shallow": ["dngn/water/toxic_bog1.png", "dngn/floor/acidic_floor0.png"],
        "dngn/waste_deep": ["dngn/water/toxic_bog2.png", "dngn/water/toxic_bog1.png"],
        # Trees & nature
        "dngn/tree": ["dngn/trees/tree3.png", "dngn/trees/tree4.png"],
        "dngn/tree_snow": ["dngn/trees/tree_dead1.png", "dngn/trees/tree3.png"],
        "dngn/tree_mangrove": ["dngn/trees/mangrove1.png", "dngn/trees/tree3.png"],
        "dngn/brake": ["dngn/trees/mangrove2.png", "dngn/trees/tree5.png"],
        # Traps & runes
        "dngn/trap_generic": ["dngn/traps/bolt.png", "dngn/traps/alarm.png"],
        "dngn/trap_alarm": ["dngn/traps/alarm.png"],
        "dngn/trap_pit": ["dngn/traps/shaft.png", "dngn/floor/mystic_chasm0.png"],
        "dngn/trap_teleport": ["dngn/traps/archmage.png", "dngn/traps/binding_sigil.png"],
        "dngn/trap_curse": ["dngn/traps/devourer.png", "dngn/traps/binding_sigil.png"],
        "dngn/trap_web": ["dngn/traps/cobweb_none_0.png", "dngn/traps/cobweb_NESW.png"],
        "dngn/glyph": ["dngn/traps/binding_sigil.png", "dngn/floor/runelight0.png"],
        "dngn/mirror": ["dngn/vaults/golden_statue_1.png", "dngn/floor/runelight0.png"],
        # Shops & buildings
        "dngn/shop_general": ["dngn/shops/shop_general.png", "dngn/shops/enter_shop.png"],
        "dngn/shop_armour": ["dngn/shops/shop_armour.png", "dngn/shops/enter_shop.png"],
        "dngn/shop_weapon": ["dngn/shops/shop_weapon.png", "dngn/shops/enter_shop.png"],
        "dngn/shop_temple": ["dngn/altars/ashenzari.png", "dngn/altars/beogh.png"],
        "dngn/shop_alchemy": ["dngn/shops/shop_potions.png", "dngn/shops/enter_shop.png"],
        "dngn/shop_magic": ["dngn/shops/shop_wands.png", "dngn/shops/shop_scrolls.png"],
        "dngn/shop_black_market": ["dngn/shops/shop_gadgets.png", "dngn/shops/abandoned_shop.png"],
        "dngn/shop_home": ["dngn/shops/enter_shop.png", "dngn/shops/shop_general.png"],
        "dngn/shop_books": ["dngn/shops/shop_books.png", "dngn/shops/shop_scrolls.png"],
        "dngn/shop_jewellery": ["dngn/shops/shop_jewellery.png", "dngn/shops/enter_shop.png"],
        "dngn/shop_food": ["dngn/shops/shop_food.png", "dngn/shops/shop_general.png"],
        "dngn/shop_museum": ["dngn/vaults/golden_iron_statue.png", "dngn/shops/enter_shop.png"],
        "dngn/building": ["dngn/shops/enter_shop.png", "dngn/shops/shop_gadgets.png"],
    }
    entries = []
    used_keys = set()
    for key, cands in named.items():
        rel = pick_existing(safe_files, cands)
        entries.append((key, safe_files[rel]))
        used_keys.add(key)
    return entries


def curate_mon_atlas(safe_files):
    """Pack curated, deduplicated CC0 monster sprites (excluding tentacles & numbered dupes)."""
    mon_files = sorted(
        rel for rel in safe_files
        if rel.startswith("mon/")
        and not rel.startswith("mon/tentacles/")
        and not rel.startswith("mon/fungi_plants/mold_glowing")
    )
    entries = []
    seen_stems = set()
    # Deduplicate trailing variant numbers like foo1.png / foo2.png while keeping distinct monsters
    for rel in mon_files:
        parts = rel.split("/")
        subdir = parts[1] if len(parts) > 2 else "misc"
        stem = os.path.splitext(parts[-1])[0]
        base_stem = re.sub(r"[_-]?\d+$", "", stem)
        # Skip animation frames / duplicate variants for compact atlas
        if (subdir, base_stem) in seen_stems and re.search(r"\d+$", stem):
            continue
        seen_stems.add((subdir, base_stem))
        key = f"mon/{slugify(subdir)}_{slugify(stem)}" if subdir != "misc" else f"mon/{slugify(stem)}"
        # Ensure max 63 chars and unique
        key = key[:60]
        if any(k == key for k, _ in entries):
            continue
        entries.append((key, safe_files[rel]))
    return entries


def curate_item_atlas(safe_files):
    """Pack curated, deduplicated CC0 item sprites across all item categories."""
    item_files = sorted(rel for rel in safe_files if rel.startswith("item/"))
    entries = []
    seen_stems = set()
    for rel in item_files:
        parts = rel.split("/")
        subdir = parts[1] if len(parts) > 2 else "misc"
        stem = os.path.splitext(parts[-1])[0]
        base_stem = re.sub(r"[_-]?\d+$", "", stem)
        # Keep color/material variants, deduplicate numbered copies >1
        if (subdir, base_stem) in seen_stems and re.search(r"[2-9]$|\d\d$", stem):
            continue
        seen_stems.add((subdir, base_stem))
        key = f"item/{slugify(subdir)}_{slugify(stem)}" if subdir != "misc" else f"item/{slugify(stem)}"
        key = key[:60]
        if any(k == key for k, _ in entries):
            continue
        entries.append((key, safe_files[rel]))
    return entries


def curate_player_atlas(safe_files):
    """Pack canonical paperdoll overlay keys + curated race base sprites."""
    canonical = {
        # Guaranteed paperdoll overlay keys (from contract #114)
        "player/armor_robe": ["player/body/robe_blue.png", "player/body/robe_black.png"],
        "player/armor_leather": ["player/body/leather_armour.png", "player/body/leather2.png"],
        "player/armor_chain": ["player/body/chainmail.png", "player/body/chainmail2.png"],
        "player/armor_plate": ["player/body/bplate_metal1.png", "player/body/crystal_plate.png"],
        "player/armor_dragon": ["player/body/dragonarm_red.png", "player/body/dragonarm_golden.png"],
        "player/cloak_basic": ["player/cloak/brown.png", "player/cloak/gray.png"],
        "player/cloak_magic": ["player/cloak/blue.png", "player/cloak/magenta.png"],
        "player/helm_cap": ["player/head/cap_blue.png", "player/head/cap_black1.png"],
        "player/helm_iron": ["player/head/fhelm_gray3.png", "player/head/helm_gimli.png"],
        "player/helm_crown": ["player/head/crown_gold1.png", "player/head/crown_gold2.png"],
        "player/weapon_sword": ["player/hand1/long_sword_slant.png", "player/hand1/aragorn.png"],
        "player/weapon_axe": ["player/hand1/broad_axe.png", "player/hand1/demon_axe.png"],
        "player/weapon_polearm": ["player/hand1/halberd.png", "player/hand1/crystal_spear.png"],
        "player/weapon_mace": ["player/hand1/mace.png", "player/hand1/great_mace.png"],
        "player/weapon_staff": ["player/hand1/quarterstaff.png", "player/hand1/great_staff.png"],
        "player/weapon_bow": ["player/hand1/bow.png", "player/hand1/great_bow.png"],
        "player/shield_buckler": ["player/hand2/buckler_round.png", "player/hand2/buckler_green.png"],
        "player/shield_kite": ["player/hand2/kite_shield_kite1.png", "player/hand2/kite_shield_round1.png"],
        "player/shield_tower": ["player/hand2/tower_shield_gold.png", "player/hand2/tower_shield_green.png"],
        "player/boots_basic": ["player/boots/middle_brown.png", "player/boots/short_brown.png"],
        # Curated race base sprites
        "player/race_human": ["player/base/human_m.png", "player/base/human2_m.png"],
        "player/race_demigod": ["player/base/demigod_m.png", "player/base/human_m.png"],
        "player/race_hobbit": ["player/base/halfling_m.png", "player/base/gnome_m.png"],
        "player/race_gnome": ["player/base/gnome_m.png", "player/base/halfling_m.png"],
        "player/race_dwarf": ["player/base/dwarf_m.png", "player/base/deep_dwarf_m.png"],
        "player/race_deep_dwarf": ["player/base/deep_dwarf_m.png", "player/base/dwarf_m.png"],
        "player/race_elf": ["player/base/elf_m.png", "player/base/deep_elf_m.png"],
        "player/race_dark_elf": ["player/base/deep_elf_m.png", "player/base/elf_m.png"],
        "player/race_orc": ["player/base/orc_m.png", "player/base/lorc_m0.png"],
        "player/race_troll": ["player/base/troll_m.png", "player/base/oni_green_m.png"],
        "player/race_ogre": ["player/base/oni_red_m.png", "player/base/troll_m.png"],
        "player/race_kobold": ["player/base/kobold_m.png", "player/base/gnoll_m.png"],
        "player/race_gnoll": ["player/base/gnoll_m.png", "player/base/kobold_m.png"],
        "player/race_draconian": ["player/base/draconian_red.png", "player/base/draconian.png"],
        "player/race_demonspawn": ["player/base/demonspawn_red_m.png", "player/base/demonspawn_black_m.png"],
        "player/race_gargoyle": ["player/base/gargoyle_m.png", "player/base/gargoyle_brown_m.png"],
        "player/race_vampire": ["player/base/vampire_m.png", "player/base/human_m.png"],
        "player/race_ghoul": ["player/base/ghoul_m.png", "player/base/revenant.png"],
        "player/race_skeleton": ["player/base/revenant.png", "player/base/ghoul_m.png"],
        "player/race_mummy": ["player/base/mummy_m.png", "player/base/revenant.png"],
        "player/race_spectre": ["player/base/poltergeist.png", "player/base/shadow.png"],
        "player/race_shadow": ["player/base/shadow.png", "player/base/poltergeist.png"],
        "player/race_spriggan": ["player/base/spriggan_m.png", "player/base/elf_m.png"],
        "player/race_minotaur": ["player/base/minotaur_m.png", "player/base/troll_m.png"],
        "player/race_centaur": ["player/base/gale_centaur_m.png", "player/base/minotaur_m.png"],
        "player/race_frog": ["player/base/frog_m.png", "player/base/frog2_m.png"],
        "player/race_formicid": ["player/base/formicid.png", "player/base/coglin.png"],
        "player/race_coglin": ["player/base/coglin.png", "player/base/gargoyle_m.png"],
        "player/race_octopode": ["player/base/octopode1.png", "player/base/naga_blue_m.png"],
        "player/race_vine": ["player/base/vine_stalker_green_m.png", "player/base/spriggan_m.png"],
        "player/race_djinni": ["player/base/djinni_gold_m.png", "player/base/demigod_m.png"],
        "player/race_tengu": ["player/base/tengu_winged_m.png", "player/base/demigod_m.png"],
        "player/race_meteoran": ["player/base/meteoran_m.png", "player/base/demigod_m.png"],
        "player/race_naga": ["player/base/naga_green_m.png", "player/base/naga_blue_m.png"],
        "player/race_merfolk": ["player/base/merfolk_m.png", "player/base/elf_m.png"],
    }
    entries = []
    for key, cands in canonical.items():
        rel = pick_existing(safe_files, cands)
        entries.append((key, safe_files[rel]))
    return entries


def curate_misc_atlas(safe_files):
    """Pack guaranteed canonical misc/ status badges, cursors, masks, and VFX."""
    canonical = {
        "misc/sleeping": ["misc/icons/sleeping.png"],
        "misc/unaware": ["misc/icons/unaware.png"],
        "misc/fleeing": ["misc/icons/fleeing.png"],
        "misc/confused": ["misc/icons/confused.png"],
        "misc/blind": ["misc/icons/blind.png"],
        "misc/hasted": ["misc/icons/hasted.png"],
        "misc/slowed": ["misc/icons/slowed.png"],
        "misc/friendly": ["misc/icons/friendly.png", "misc/icons/heart.png"],
        "misc/summoned": ["misc/icons/summoned.png", "misc/icons/minion.png"],
        "misc/poison": ["misc/icons/poison.png"],
        "misc/stunned": ["misc/icons/dazed.png", "misc/icons/paralysed.png"],
        "misc/cursor": ["misc/cursor.png"],
        "misc/cursor_red": ["misc/cursor_red.png"],
        "misc/cursor_green": ["misc/cursor_green.png"],
        "misc/stack_plus": ["misc/icons/item_stack1.png", "misc/icons/item_stack2.png"],
        "misc/invis_ghost": ["misc/icons/invis_known.png", "misc/icons/invis_remembered.png"],
        "misc/water_mask": ["misc/mask_shallow_water.png", "misc/mask_deep_water.png"],
        "misc/lava_mask": ["misc/mask_lava.png"],
        "misc/fx_bolt": ["effect/bolt0.png", "effect/bolt01.png"],
        "misc/fx_fire": ["effect/cloud_fire0.png", "effect/flame0.png"],
        "misc/fx_cold": ["effect/cloud_cold0.png", "effect/iceblast0.png"],
        "misc/fx_elec": ["effect/electric_arc0.png", "effect/cloud_electricity_trail0.png"],
        "misc/fx_poison": ["effect/cloud_poison0.png"],
        "misc/fx_magic": ["effect/cloud_magic_trail0.png", "effect/antimagic0.png"],
        # Bonus handy overlays
        "misc/dazed": ["misc/icons/dazed.png"],
        "misc/mute": ["misc/icons/mute.png"],
        "misc/corroded": ["misc/icons/corroded.png"],
        "misc/berserk": ["misc/icons/frenzied.png"],
        "misc/petrified": ["misc/icons/petrified.png"],
        "misc/threat_easy": ["misc/monster_threat_easy.png", "misc/cursor_green.png"],
        "misc/threat_tough": ["misc/monster_threat_tough.png", "misc/cursor.png"],
        "misc/threat_nasty": ["misc/monster_threat_nasty.png", "misc/cursor_red.png"],
    }
    entries = []
    for key, cands in canonical.items():
        rel = pick_existing(safe_files, cands)
        entries.append((key, safe_files[rel]))
    return entries


def map_feature(feat, dngn_keys):
    name = feat["name"].upper()
    attr = feat["d_attr"]
    tint = "FFFFFF"

    if name in ("NONE",):
        return "dngn/floor_void", "FFFFFF"
    if "GLASS_WALL" in name:
        return "dngn/wall_crystal", "C8F0FF"
    if "GLASS_FLOOR" in name:
        return "dngn/floor_glass", "D8F8FF"
    if "GLASS_DOOR" in name:
        if "OPEN" in name:
            return "dngn/door_glass_open", "FFFFFF"
        if "BROKEN" in name:
            return "dngn/door_glass_broken", "FFFFFF"
        return "dngn/door_glass_closed", "FFFFFF"
    if "CURTAIN" in name:
        return ("dngn/door_open" if "OPEN" in name else "dngn/door_closed"), "D890D8"
    if "DOOR" in name:
        if "SECRET" in name:
            return "dngn/wall_granite", "FFFFFF"
        if "OPEN" in name:
            return "dngn/door_open", "FFFFFF"
        if "BROKEN" in name:
            return "dngn/door_broken", "FFFFFF"
        if "LOCKED" in name or "JAMMED" in name:
            return "dngn/door_locked", "FFFFFF"
        return "dngn/door_closed", "FFFFFF"
    if "UP_STAIR" in name:
        return "dngn/stair_up", "FFFFFF"
    if "DOWN_STAIR" in name:
        return "dngn/stair_down", "FFFFFF"
    if "SHAFT_UP" in name:
        return "dngn/shaft_up", "FFFFFF"
    if "SHAFT_DOWN" in name:
        return "dngn/shaft_down", "FFFFFF"
    if "QUEST_ENTER" in name:
        return "dngn/portal_quest", "FFFFFF"
    if "TOWN_EXIT" in name or name == "TOWN":
        return "dngn/portal_town", "FFFFFF"
    if name == "ENTRANCE":
        return "dngn/portal_dungeon", "FFFFFF"
    if "ARENA_GATE" in name:
        return "dngn/portal_arena", "FFFFFF"
    if "WEB" in name:
        return "dngn/trap_web", "FFFFFF"
    if "GLYPH" in name or "EXPLOSIVE_RUNE" in name or "SEMI_PUN" in name:
        return "dngn/glyph", ("FF7878" if "EXPLOSIVE" in name else "FFFFFF")
    if "MIRROR" in name:
        return "dngn/mirror", "B0E8FF"
    if "PATTERN" in name:
        return "dngn/floor_rune", ATTR_TINT.get(attr, "FFFFFF")
    if "TRAP" in name or name in ("INVIS", "UNDETECTED", "SHADOW_ZAP"):
        if "PIT" in name or "TRAPDOOR" in name:
            return "dngn/trap_pit", "FFFFFF"
        if "ALARM" in name:
            return "dngn/trap_alarm", "FFFFFF"
        if "TELEPORT" in name or "OPEN" in name:
            return "dngn/trap_teleport", "FFFFFF"
        if "CURSE" in name or "ARMAGEDDON" in name:
            return "dngn/trap_curse", "FFFFFF"
        return "dngn/trap_generic", ATTR_TINT.get(attr, "FFFFFF")
    if "GENERAL_STORE" in name:
        return "dngn/shop_general", "FFFFFF"
    if "ARMOURY" in name or "DRAGONSKIN" in name:
        return "dngn/shop_armour", "FFFFFF"
    if "WEAPON_SMITHS" in name:
        return "dngn/shop_weapon", "FFFFFF"
    if "TEMPLE" in name:
        return "dngn/shop_temple", "FFFFFF"
    if "ALCHEMY" in name:
        return "dngn/shop_alchemy", "FFFFFF"
    if "MAGIC_SHOP" in name:
        return "dngn/shop_magic", "FFFFFF"
    if "BLACK_MARKET" in name:
        return "dngn/shop_black_market", "FFFFFF"
    if name == "HOME":
        return "dngn/shop_home", "FFFFFF"
    if "BOOKSTORE" in name:
        return "dngn/shop_books", "FFFFFF"
    if "JEWELER" in name:
        return "dngn/shop_jewellery", "FFFFFF"
    if "SHROOMERY" in name:
        return "dngn/shop_food", "FFFFFF"
    if "MUSEUM" in name:
        return "dngn/shop_museum", "FFFFFF"
    if "BUILDING_" in name:
        return "dngn/building", "FFFFFF"
    if "DEEP_WATER" in name:
        return "dngn/water_deep", "FFFFFF"
    if "SHALLOW_WATER" in name:
        return "dngn/water_shallow", "FFFFFF"
    if "DEEP_LAVA" in name:
        return "dngn/lava_deep", "FFFFFF"
    if "SHALLOW_LAVA" in name:
        return "dngn/lava_shallow", "FFFFFF"
    if "DEEP_WASTE" in name:
        return "dngn/waste_deep", "FFFFFF"
    if "SHALLOW_WASTE" in name:
        return "dngn/waste_shallow", "FFFFFF"
    if "SWAMP" in name:
        return "dngn/floor_swamp", "FFFFFF"
    if "DARK_PIT" in name or "CREVASSE" in name:
        return "dngn/floor_void", "FFFFFF"
    if "SNOW_TREE" in name:
        return "dngn/tree_snow", "D8F0FF"
    if "TREE" in name:
        return "dngn/tree", "FFFFFF"
    if "FLOWER" in name:
        return "dngn/floor_flower", "FFFFFF"
    if "BRAKE" in name:
        return "dngn/brake", "FFFFFF"
    if "GRASS" in name:
        return "dngn/floor_grass", "FFFFFF"
    if "DIRT" in name:
        return "dngn/floor_dirt", "FFFFFF"
    if "SNOW_FLOOR" in name:
        return "dngn/floor_snow", "FFFFFF"
    if "ICE_FLOOR" in name:
        return "dngn/floor_ice", "FFFFFF"
    if "SLUSH" in name:
        return "dngn/floor_slush", "FFFFFF"
    if "SNOW_WALL" in name or "ICE_WALL" in name or "GLACIER" in name:
        return "dngn/wall_ice", "FFFFFF"
    if "MOUNTAIN" in name:
        return "dngn/wall_mountain", "FFFFFF"
    if "RUBBLE" in name:
        return "dngn/rubble", "FFFFFF"
    if "MAGMA" in name:
        return ("dngn/wall_vein_gold" if "TREASURE" in name else "dngn/wall_magma"), "FFFFFF"
    if "QUARTZ" in name:
        return ("dngn/wall_vein_gold" if "TREASURE" in name else "dngn/wall_quartz"), "FFFFFF"
    if "PERMANENT" in name or "SOLID" in name:
        return "dngn/wall_perm", "FFFFFF"
    if "GRANITE" in name or "WALL" in name or "INNER" in name or "OUTER" in name:
        return "dngn/wall_granite", "FFFFFF"
    if "STREAM" in name:
        return "dngn/water_shallow", "FFFFFF"
    return "dngn/floor_stone", tint


def map_dungeon_branch(dun):
    name = dun["name"].lower()
    if "wilderness" in name:
        return "dngn/floor_grass", "dngn/wall_mountain", "FFFFFF", "FFFFFF"
    if "camelot" in name or "castle" in name and "crystal" not in name and "snow" not in name:
        return "dngn/floor_cobble", "dngn/wall_vault", "FFFFFF", "FFFFFF"
    if "orc" in name or "warrens" in name or "hideout" in name:
        return "dngn/floor_pebble", "dngn/wall_orc", "FFFFFF", "FFFFFF"
    if "labyrinth" in name or "mine" in name or "man cave" in name:
        return "dngn/floor_depthstone", "dngn/wall_stone", "FFFFFF", "FFFFFF"
    if "dragon" in name:
        return "dngn/floor_cobalt", "dngn/wall_volcanic" if False else "dngn/wall_magma", "FFFFFF", "FFFFFF"
    if "graveyard" in name or "pyramid" in name:
        return "dngn/floor_crypt", "dngn/wall_tomb" if "pyramid" in name else "dngn/wall_catacomb", "FFFFFF", "FFFFFF"
    if "witch wood" in name or "forest" in name or "oz" in name:
        return "dngn/floor_grass", "dngn/wall_vines", "FFFFFF", "FFFFFF"
    if "volcano" in name or "hell" in name or "disaster" in name:
        return "dngn/floor_cobalt", "dngn/wall_hell", "FF9880", "FFFFFF"
    if "heaven" in name or "olympus" in name or "asgard" in name or "meru" in name:
        return "dngn/floor_marble", "dngn/wall_marble", "FFFFFF", "FFFFFF"
    if "numenor" in name or "atlantis" in name or "sea" in name or "tidal" in name:
        return "dngn/floor_limestone", "dngn/wall_cobalt", "B8E4FF", "FFFFFF"
    if "r'lyeh" in name or "icky" in name or "chameleon" in name:
        return "dngn/floor_swamp", "dngn/wall_slime", "FFFFFF", "FFFFFF"
    if "crystal" in name or "anti-magic" in name:
        return "dngn/floor_crystal", "dngn/wall_crystal", "FFFFFF", "FFFFFF"
    if "snow" in name or "eyrie" in name:
        return "dngn/floor_ice", "dngn/wall_ice", "FFFFFF", "FFFFFF"
    if "dark cave" in name or "anti-melee" in name or "mystery" in name:
        return "dngn/floor_bmaus", "dngn/wall_abyss", "FFFFFF", "FFFFFF"
    if "giant" in name or "lonely mountain" in name or "mountain" in name or "troll" in name:
        return "dngn/floor_pebble", "dngn/wall_lair", "FFFFFF", "FFFFFF"
    if "arena" in name or "battlefield" in name:
        return "dngn/floor_blade", "dngn/wall_sandstone", "FFFFFF", "FFFFFF"
    return "dngn/floor_stone", "dngn/wall_granite", "FFFFFF", "FFFFFF"


def build_token_index(keys):
    idx = {}
    for k in keys:
        idx[k] = set(tokenize(k.split("/", 1)[1]))
    return idx


def best_match(name_tokens, preferred_prefixes, key_tokens, fallback_key, boost_tokens=None):
    best_k = None
    best_score = 0.0
    boost = set(boost_tokens or ())
    nt = set(name_tokens)
    for k, kt in key_tokens.items():
        if preferred_prefixes and not any(k.startswith(p) for p in preferred_prefixes):
            continue
        overlap = nt & kt
        if not overlap and not (boost & kt):
            continue
        score = len(overlap) * 3.0 + len(boost & kt) * 1.2 - abs(len(kt) - len(nt)) * 0.15
        if score > best_score:
            best_score = score
            best_k = k
    if best_k and best_score >= 2.0:
        return best_k, True
    return fallback_key, False


def map_object(obj, item_tokens, item_keys_list):
    tval = obj["tval"]
    name = obj["name"]
    attr = obj["d_attr"]
    toks = tokenize(name)

    def pick_key(substrs):
        for s in substrs:
            for k in item_keys_list:
                if s in k:
                    return k
        return item_keys_list[0]

    # TVAL-guided semantic matching
    # Weapons
    if tval == 23:  # TV_SWORD
        fb = pick_key(["item/weapon_long_sword", "item/weapon_short_sword"])
        k, hit = best_match(toks, ["item/weapon_"], item_tokens, fb, ["sword", "blade"])
        return k, ("FFFFFF" if hit else ATTR_TINT.get(attr, "FFFFFF"))
    if tval == 22:  # TV_POLEARM
        fb = pick_key(["item/weapon_halberd", "item/weapon_broad_axe", "item/weapon_spear"])
        k, hit = best_match(toks, ["item/weapon_"], item_tokens, fb, ["axe", "halberd", "spear"])
        return k, ("FFFFFF" if hit else ATTR_TINT.get(attr, "FFFFFF"))
    if tval == 21:  # TV_HAFTED
        fb = pick_key(["item/weapon_mace", "item/weapon_quarterstaff", "item/weapon_whip"])
        k, hit = best_match(toks, ["item/weapon_", "item/staff_"], item_tokens, fb, ["mace", "staff", "hammer", "flail"])
        return k, ("FFFFFF" if hit else ATTR_TINT.get(attr, "FFFFFF"))
    if tval == 20:  # TV_DIGGING
        fb = pick_key(["item/weapon_hand_axe", "item/weapon_spiked_flail", "item/weapon_mace"])
        k, hit = best_match(toks, ["item/weapon_"], item_tokens, fb, ["pick", "axe"])
        return k, "FFFFFF"
    if tval == 19:  # TV_BOW
        fb = pick_key(["item/weapon_ranged_longbow", "item/weapon_ranged_arbalest", "item/weapon_ranged_sling"])
        k, hit = best_match(toks, ["item/weapon_"], item_tokens, fb, ["bow", "sling", "crossbow", "arbalest"])
        return k, "FFFFFF"
    if tval in (16, 17, 18):  # SHOT, ARROW, BOLT
        fb = pick_key(["item/ammo_arrow", "item/ammo_bolt", "item/ammo_stone", "item/weapon_ranged_"])
        k, hit = best_match(toks, ["item/ammo_", "item/weapon_"], item_tokens, fb, ["arrow", "bolt", "stone", "dart"])
        return k, "FFFFFF"
    # Armor
    if tval in (36, 37, 38):  # SOFT_ARMOR, HARD_ARMOR, DRAG_ARMOR
        fb = pick_key(["item/armour_dragon", "item/armour_plate", "item/armour_chain_mail", "item/armour_leather", "item/armour_robe"])
        if tval == 38:
            fb = pick_key(["item/armour_dragon", "item/armour_plate"])
        elif tval == 37:
            fb = pick_key(["item/armour_plate", "item/armour_chain_mail"])
        else:
            fb = pick_key(["item/armour_leather", "item/armour_robe"])
        k, hit = best_match(toks, ["item/armour_"], item_tokens, fb)
        return k, ("FFFFFF" if hit and tval != 38 else ATTR_TINT.get(attr, "FFFFFF"))
    if tval == 35:  # TV_CLOAK
        fb = pick_key(["item/armour_cloak", "item/armour_scarf"])
        k, hit = best_match(toks, ["item/armour_"], item_tokens, fb, ["cloak"])
        return k, ATTR_TINT.get(attr, "FFFFFF")
    if tval == 34:  # TV_SHIELD
        fb = pick_key(["item/armour_shields_kite", "item/armour_shields_buckler", "item/armour_shields_"])
        k, hit = best_match(toks, ["item/armour_"], item_tokens, fb, ["shield", "buckler"])
        return k, "FFFFFF"
    if tval in (32, 33):  # HELM, CROWN
        fb = pick_key(["item/armour_headgear_crown" if tval == 33 else "item/armour_headgear_helmet", "item/armour_headgear_"])
        k, hit = best_match(toks, ["item/armour_"], item_tokens, fb, ["crown" if tval == 33 else "helmet", "cap"])
        return k, "FFFFFF"
    if tval == 31:  # TV_GLOVES
        fb = pick_key(["item/armour_gloves", "item/armour_gauntlets"])
        k, hit = best_match(toks, ["item/armour_"], item_tokens, fb, ["gloves", "gauntlet"])
        return k, "FFFFFF"
    if tval == 30:  # TV_BOOTS
        fb = pick_key(["item/armour_boots"])
        k, hit = best_match(toks, ["item/armour_"], item_tokens, fb, ["boots"])
        return k, "FFFFFF"
    # Jewelry
    if tval == 45:  # TV_RING
        fb = pick_key(["item/ring_"])
        k, hit = best_match(toks, ["item/ring_"], item_tokens, fb)
        return k, ATTR_TINT.get(attr, "FFFFFF")
    if tval == 40:  # TV_AMULET
        fb = pick_key(["item/amulet_"])
        k, hit = best_match(toks, ["item/amulet_"], item_tokens, fb)
        return k, ATTR_TINT.get(attr, "FFFFFF")
    # Consumables & devices
    if tval in (75, 76):  # POTION, FLASK
        fb = pick_key(["item/potion_"])
        k, hit = best_match(toks, ["item/potion_"], item_tokens, fb)
        return k, ATTR_TINT.get(attr, "FFFFFF")
    if tval == 70:  # SCROLL
        fb = pick_key(["item/scroll_"])
        k, hit = best_match(toks, ["item/scroll_"], item_tokens, fb)
        return k, "FFFFFF"
    if tval == 55:  # STAFF
        fb = pick_key(["item/staff_", "item/wand_"])
        k, hit = best_match(toks, ["item/staff_", "item/wand_"], item_tokens, fb)
        return k, ATTR_TINT.get(attr, "FFFFFF")
    if tval == 65:  # WAND
        fb = pick_key(["item/wand_"])
        k, hit = best_match(toks, ["item/wand_"], item_tokens, fb)
        return k, ATTR_TINT.get(attr, "FFFFFF")
    if tval == 66:  # ROD
        fb = pick_key(["item/wand_i_", "item/wand_"])
        k, hit = best_match(toks, ["item/wand_", "item/rod_"], item_tokens, fb)
        return k, ATTR_TINT.get(attr, "FFFFFF")
    if tval in (80, 77):  # FOOD (sval < 25 are mushrooms!), PARCHMENT
        if tval == 80 and obj["sval"] < 25:
            fb = pick_key(["item/food_fruit", "item/food_strawberry", "item/food_"])
            return fb, ATTR_TINT.get(attr, "FFFFFF")
        fb = pick_key(["item/food_bread_ration", "item/food_ration", "item/food_"])
        k, hit = best_match(toks, ["item/food_", "item/parchment_"], item_tokens, fb)
        return k, "FFFFFF"
    if tval >= 90 and tval <= 115:  # Spellbooks
        fb = pick_key(["item/book_"])
        k, hit = best_match(toks, ["item/book_"], item_tokens, fb)
        return k, ATTR_TINT.get(attr, "FFFFFF")
    if tval == 100 or tval == 127:  # GOLD
        fb = pick_key(["item/gold_gold_pile", "item/gold_"])
        return fb, "FFFFFF"
    if tval == 39:  # LITE
        fb = pick_key(["item/misc_lantern", "item/misc_lamp", "item/misc_"])
        k, hit = best_match(toks, ["item/misc_", "item/gem_"], item_tokens, fb, ["lantern", "lamp", "orb"])
        return k, "FFFFFF"
    if tval == 7:  # CHEST
        fb = pick_key(["item/misc_box", "item/misc_"])
        return fb, "FFFFFF"
    if tval in (1, 2, 3, 5, 9, 10, 11, 12, 13, 14):  # Junk/corpses/statues/figurines/whistles/etc.
        fb = pick_key(["item/misc_bone", "item/misc_crystal", "item/misc_"])
        k, hit = best_match(toks, ["item/misc_", "item/gem_", "item/food_"], item_tokens, fb)
        return k, ATTR_TINT.get(attr, "FFFFFF")

    fb = pick_key(["item/misc_orb", "item/gem_", "item/misc_"])
    k, hit = best_match(toks, ["item/"], item_tokens, fb)
    return k, ("FFFFFF" if hit else ATTR_TINT.get(attr, "FFFFFF"))


EXPLICIT_MONSTER_TILES = {
    "rift lancer": ("mon/abyss_abyssal_acolyte", "FFFFFF"),
    "solar arcanist": ("mon/humanoids_arcanist", "FFE890"),
    "null-weave orb": ("mon/nonliving_orb_of_entropy", "FFFFFF"),
    "void disruptor": ("mon/abyss_worldbinder", "FFFFFF"),
    "acid-spore turret": ("mon/fungi_plants_oklob_plant", "FFFFFF"),
    "venom-shred basilisk": ("mon/animals_basilisk", "7CF088"),
    "harpoon marauder": ("mon/demihumanoids_merfolk_impaler", "FFFFFF"),
    "ironclad charger": ("mon/humanoids_juggernaut", "FFFFFF"),
    "golem forgemaster": ("mon/humanoids_ironbound_mechanist", "FFFFFF"),
    "apex rift warden": ("mon/abyss_herald_of_the_abyss", "FFFFFF"),
}


def map_monster(mon, mon_tokens, mon_keys_list, item_keys_list):
    if mon["id"] == 0:
        return "mon/humanoids_human" if "mon/humanoids_human" in mon_tokens else mon_keys_list[0], "FFFFFF"
    name = mon["name"]
    explicit_hit = EXPLICIT_MONSTER_TILES.get(name.strip().lower())
    if explicit_hit and explicit_hit[0] in mon_tokens:
        return explicit_hit
    ch = mon["d_char"]
    attr = mon["d_attr"]
    toks = tokenize(name)

    def pick_mon(substrs):
        for s in substrs:
            for k in mon_keys_list:
                if s in k:
                    return k
        return mon_keys_list[0]

    # Map Angband d_char -> preferred DCSS mon/ subdirs & fallback sprite
    char_map = {
        "d": (["mon/dragons_", "mon/animals_"], pick_mon(["mon/dragons_fire_dragon", "mon/dragons_"])),
        "D": (["mon/dragons_", "mon/unique_"], pick_mon(["mon/dragons_golden_dragon", "mon/dragons_"])),
        "u": (["mon/demons_", "mon/panlord_"], pick_mon(["mon/demons_crimson_imp", "mon/demons_"])),
        "U": (["mon/demons_", "mon/panlord_", "mon/unique_"], pick_mon(["mon/demons_balrug", "mon/demons_executioner", "mon/demons_"])),
        "z": (["mon/undead_"], pick_mon(["mon/undead_zombie", "mon/undead_ghoul", "mon/undead_"])),
        "s": (["mon/undead_"], pick_mon(["mon/undead_skeleton", "mon/undead_"])),
        "L": (["mon/undead_", "mon/unique_"], pick_mon(["mon/undead_lich", "mon/undead_ancient_lich", "mon/undead_"])),
        "V": (["mon/undead_", "mon/unique_"], pick_mon(["mon/undead_vampire", "mon/undead_"])),
        "W": (["mon/undead_"], pick_mon(["mon/undead_wraith", "mon/undead_shadow", "mon/undead_"])),
        "G": (["mon/undead_"], pick_mon(["mon/undead_phantom", "mon/undead_ghost", "mon/undead_"])),
        "M": (["mon/undead_", "mon/animals_", "mon/mutantbeast_"], pick_mon(["mon/undead_mummy", "mon/animals_hydra", "mon/undead_"])),
        "H": (["mon/animals_", "mon/mutantbeast_"], pick_mon(["mon/animals_hydra", "mon/animals_chimera", "mon/animals_"])),
        "o": (["mon/humanoids_"], pick_mon(["mon/humanoids_orc", "mon/humanoids_"])),
        "T": (["mon/humanoids_", "mon/demihumanoids_"], pick_mon(["mon/humanoids_troll", "mon/humanoids_"])),
        "O": (["mon/humanoids_", "mon/demihumanoids_"], pick_mon(["mon/humanoids_ogre", "mon/humanoids_"])),
        "P": (["mon/humanoids_", "mon/demihumanoids_", "mon/unique_"], pick_mon(["mon/humanoids_hill_giant", "mon/humanoids_fire_giant", "mon/humanoids_"])),
        "k": (["mon/humanoids_"], pick_mon(["mon/humanoids_kobold", "mon/humanoids_"])),
        "h": (["mon/humanoids_", "mon/demihumanoids_"], pick_mon(["mon/humanoids_deep_elf", "mon/humanoids_dwarf", "mon/humanoids_"])),
        "p": (["mon/humanoids_", "mon/unique_"], pick_mon(["mon/humanoids_human", "mon/humanoids_necromancer", "mon/humanoids_"])),
        "t": (["mon/humanoids_"], pick_mon(["mon/humanoids_human", "mon/humanoids_"])),
        "S": (["mon/animals_"], pick_mon(["mon/animals_tarantella", "mon/animals_jumping_spider", "mon/animals_wolf_spider", "mon/animals_"])),
        "j": (["mon/amorphous_", "mon/fungi_plants_"], pick_mon(["mon/amorphous_jelly", "mon/amorphous_acid_blob", "mon/amorphous_"])),
        "i": (["mon/amorphous_", "mon/fungi_plants_"], pick_mon(["mon/amorphous_slime", "mon/amorphous_jelly", "mon/amorphous_"])),
        "g": (["mon/nonliving_", "mon/statues_"], pick_mon(["mon/nonliving_iron_golem", "mon/nonliving_crystal_guardian", "mon/nonliving_"])),
        "E": (["mon/nonliving_", "mon/demons_"], pick_mon(["mon/nonliving_fire_elemental", "mon/nonliving_air_elemental", "mon/nonliving_"])),
        "v": (["mon/nonliving_"], pick_mon(["mon/nonliving_spatial_vortex", "mon/nonliving_twister", "mon/nonliving_"])),
        "A": (["mon/holy_", "mon/unique_"], pick_mon(["mon/holy_angel", "mon/holy_daeva", "mon/holy_"])),
        "C": (["mon/animals_"], pick_mon(["mon/animals_wolf", "mon/animals_hound", "mon/animals_jackal", "mon/animals_"])),
        "Z": (["mon/animals_"], pick_mon(["mon/animals_hell_hound", "mon/animals_hound", "mon/animals_"])),
        "f": (["mon/animals_"], pick_mon(["mon/animals_raiju", "mon/animals_manticore", "mon/animals_warg", "mon/animals_"])),
        "B": (["mon/animals_"], pick_mon(["mon/animals_raven", "mon/animals_caustic_shrike", "mon/animals_hippogriff", "mon/animals_"])),
        "b": (["mon/animals_"], pick_mon(["mon/animals_bat", "mon/animals_vampire_bat", "mon/animals_"])),
        "J": (["mon/animals_"], pick_mon(["mon/animals_anaconda", "mon/animals_adder", "mon/animals_black_mamba", "mon/animals_"])),
        "R": (["mon/animals_"], pick_mon(["mon/animals_komodo_dragon", "mon/animals_basilisk", "mon/animals_crocodile", "mon/animals_"])),
        "r": (["mon/animals_"], pick_mon(["mon/animals_rat", "mon/animals_green_rat", "mon/animals_"])),
        "q": (["mon/animals_"], pick_mon(["mon/animals_yak", "mon/animals_elephant", "mon/animals_hog", "mon/animals_"])),
        "a": (["mon/animals_"], pick_mon(["mon/animals_clockroach", "mon/animals_radroach", "mon/animals_goliath_beetle", "mon/animals_"])),
        "c": (["mon/animals_"], pick_mon(["mon/animals_assassin_centipede", "mon/animals_goliath_beetle", "mon/animals_"])),
        "I": (["mon/animals_"], pick_mon(["mon/animals_hornet", "mon/animals_killer_bee", "mon/animals_"])),
        "K": (["mon/animals_"], pick_mon(["mon/animals_boulder_beetle", "mon/animals_goliath_beetle", "mon/animals_"])),
        "l": (["mon/animals_"], pick_mon(["mon/animals_steelbarb_worm", "mon/animals_tyrant_leech", "mon/animals_"])),
        "w": (["mon/animals_"], pick_mon(["mon/animals_ribbon_worm", "mon/animals_brain_worm", "mon/animals_"])),
        "m": (["mon/fungi_plants_"], pick_mon(["mon/fungi_plants_wandering_mushroom", "mon/fungi_plants_"])),
        ",": (["mon/fungi_plants_"], pick_mon(["mon/fungi_plants_toadstool", "mon/fungi_plants_bush", "mon/fungi_plants_"])),
        "#": (["mon/fungi_plants_", "mon/nonliving_"], pick_mon(["mon/fungi_plants_plant", "mon/nonliving_"])),
        "e": (["mon/aberrations_", "mon/eyes_"], pick_mon(["mon/aberrations_floating_eye", "mon/aberrations_shining_eye", "mon/aberrations_"])),
        "n": (["mon/humanoids_", "mon/demihumanoids_"], pick_mon(["mon/humanoids_naga", "mon/demihumanoids_naga", "mon/humanoids_"])),
        "y": (["mon/humanoids_", "mon/animals_"], pick_mon(["mon/humanoids_gnoll", "mon/humanoids_goblin", "mon/humanoids_"])),
        "Y": (["mon/animals_", "mon/humanoids_"], pick_mon(["mon/animals_polar_bear", "mon/humanoids_troll", "mon/animals_"])),
        "X": (["mon/aberrations_", "mon/nonliving_"], pick_mon(["mon/aberrations_abomination", "mon/nonliving_gargoyle", "mon/aberrations_"])),
        "Q": (["mon/aberrations_", "mon/fungi_plants_"], pick_mon(["mon/aberrations_tentacled_monstrosity", "mon/aberrations_"])),
        "F": (["mon/animals_"], pick_mon(["mon/animals_bullfrog", "mon/animals_spiny_frog", "mon/animals_"])),
        "K": (["mon/animals_"], pick_mon(["mon/animals_boulder_beetle", "mon/animals_"])),
    }

    # Mimics / animated items
    if ch in ("$", "!", "?", "=", '"', "/", "|", "\\", "[", "]", "(", "~", ","):
        if ch == ",":
            pass
        else:
            k = pick_mon(["mon/nonliving_dancing_weapon", "mon/nonliving_mimic", "mon/nonliving_"])
            return k, ATTR_TINT.get(attr, "FFFFFF")

    prefs, fb = char_map.get(ch, ([], pick_mon(["mon/aberrations_", "mon/humanoids_"])))
    k, hit = best_match(toks, prefs, mon_tokens, fb)
    if not hit and ch not in ("d", "D", "Q", "e", "v", "j", "i", "m", ","):
        # Try global monster token match only for non-strict creature classes
        k2, hit2 = best_match(toks, [], mon_tokens, fb)
        if hit2:
            k, hit = k2, True

    # Apply subtle color tinting on fallback or explicit color-coded variants (dragons/hounds/jellies/vortices)
    color_words = {"red", "blue", "green", "white", "black", "gold", "silver", "bronze", "purple", "yellow", "orange", "shadow", "crystal", "ice", "fire", "acid", "poison", "chaos"}
    tint = "FFFFFF"
    if not hit or (ch in ("d", "D", "Z", "j", "i", "v", "m", "e") and not (set(toks) & set(tokenize(k)) & color_words)):
        tint = ATTR_TINT.get(attr, "FFFFFF")
    return k, tint


def map_player_race(rid, rname, player_keys, mon_keys_list):
    def pick_mon(substrs):
        for s in substrs:
            for k in mon_keys_list:
                if s in k:
                    return k
        return "player/race_human"

    explicit = {
        "RACE_HUMAN": "player/race_human",
        "RACE_TONBERRY": "player/race_frog",
        "RACE_DEMIGOD": "player/race_demigod",
        "RACE_HOBBIT": "player/race_hobbit",
        "RACE_GNOME": "player/race_gnome",
        "RACE_DWARF": "player/race_dwarf",
        "RACE_SNOTLING": "player/race_orc",
        "RACE_HALF_TROLL": "player/race_troll",
        "RACE_AMBERITE": "player/race_demigod",
        "RACE_HIGH_ELF": "player/race_elf",
        "RACE_BARBARIAN": "player/race_human",
        "RACE_OGRE": "player/race_ogre",
        "RACE_HALF_GIANT": "player/race_ogre",
        "RACE_HALF_TITAN": "player/race_demigod",
        "RACE_CYCLOPS": "player/race_ogre",
        "RACE_YEEK": "player/race_gnoll",
        "RACE_KLACKON": "player/race_formicid",
        "RACE_KOBOLD": "player/race_kobold",
        "RACE_NIBELUNG": "player/race_deep_dwarf",
        "RACE_DARK_ELF": "player/race_dark_elf",
        "RACE_DRACONIAN": "player/race_draconian",
        "RACE_MIND_FLAYER": "player/race_octopode",
        "RACE_IMP": "player/race_demonspawn",
        "RACE_GOLEM": "player/race_gargoyle",
        "RACE_SKELETON": "player/race_skeleton",
        "RACE_ZOMBIE": "player/race_ghoul",
        "RACE_VAMPIRE": "player/race_vampire",
        "RACE_SPECTRE": "player/race_spectre",
        "RACE_SPRITE": "player/race_spriggan",
        "RACE_BEASTMAN": "player/race_minotaur",
        "RACE_ENT": "player/race_vine",
        "RACE_ARCHON": "player/race_tengu",
        "RACE_BALROG": "player/race_demonspawn",
        "RACE_DUNADAN": "player/race_human",
        "RACE_SHADOW_FAIRY": "player/race_shadow",
        "RACE_KUTAR": "player/race_gnoll",
        "RACE_ANDROID": "player/race_coglin",
        "RACE_DOPPELGANGER": "player/race_shadow",
        "RACE_WOOD_ELF": "player/race_elf",
        "RACE_HALF_ORC": "player/race_orc",
        "RACE_EINHERI": "player/race_meteoran",
        "RACE_WEREWOLF": "player/race_gnoll",
        "RACE_BOIT": "player/race_tengu",
        "RACE_BEORNING": "player/race_minotaur",
        "RACE_TOMTE": "player/race_gnome",
        "RACE_IGOR": "player/race_ghoul",
        "RACE_CENTAUR": "player/race_centaur",
        # Monster races -> crisp mon/ or player/ sprites
        "RACE_MON_JELLY": pick_mon(["mon/amorphous_jelly", "mon/amorphous_slime"]),
        "RACE_MON_SPIDER": pick_mon(["mon/animals_tarantella", "mon/animals_wolf_spider"]),
        "RACE_MON_DRAGON": pick_mon(["mon/dragons_fire_dragon", "mon/dragons_golden_dragon"]),
        "RACE_MON_LICH": pick_mon(["mon/undead_lich", "mon/undead_ancient_lich"]),
        "RACE_MON_XORN": pick_mon(["mon/aberrations_abomination", "mon/nonliving_gargoyle"]),
        "RACE_MON_ANGEL": pick_mon(["mon/holy_angel", "mon/holy_daeva"]),
        "RACE_MON_HOUND": pick_mon(["mon/animals_hound", "mon/animals_wolf"]),
        "RACE_MON_GIANT": pick_mon(["mon/humanoids_hill_giant", "mon/humanoids_fire_giant"]),
        "RACE_MON_BEHOLDER": pick_mon(["mon/aberrations_floating_eye", "mon/aberrations_shining_eye"]),
        "RACE_MON_DEMON": pick_mon(["mon/demons_balrug", "mon/demons_crimson_imp"]),
        "RACE_MON_HYDRA": pick_mon(["mon/animals_hydra"]),
        "RACE_MON_LEPRECHAUN": "player/race_spriggan",
        "RACE_MON_TROLL": "player/race_troll",
        "RACE_MON_ELEMENTAL": pick_mon(["mon/nonliving_fire_elemental", "mon/nonliving_air_elemental"]),
        "RACE_MON_SWORD": pick_mon(["mon/nonliving_dancing_weapon"]),
        "RACE_MON_GOLEM": pick_mon(["mon/nonliving_iron_golem", "mon/nonliving_crystal_guardian"]),
        "RACE_MON_QUYLTHULG": pick_mon(["mon/aberrations_tentacled_monstrosity", "mon/fungi_plants_"]),
        "RACE_MON_POSSESSOR": "player/race_spectre",
        "RACE_MON_VAMPIRE": "player/race_vampire",
        "RACE_MON_RING": pick_mon(["mon/nonliving_orb_of_fire", "mon/aberrations_shining_eye"]),
        "RACE_MON_MIMIC": pick_mon(["mon/nonliving_mimic", "mon/nonliving_dancing_weapon"]),
        "RACE_MON_CENTIPEDE": pick_mon(["mon/animals_centipede", "mon/animals_goliath_beetle"]),
        "RACE_MON_VORTEX": pick_mon(["mon/nonliving_spatial_vortex", "mon/nonliving_twister"]),
        "RACE_MON_ARMOR": pick_mon(["mon/nonliving_iron_golem", "mon/nonliving_animated_armour"]),
        "RACE_MON_ORC": "player/race_orc",
        "RACE_MON_PUMPKIN": pick_mon(["mon/fungi_plants_wandering_mushroom", "mon/fungi_plants_"]),
        "RACE_MON_MUMMY": "player/race_mummy",
    }
    key = explicit.get(rname, "player/race_human")
    return key, "FFFFFF"


def verify_png_header(path):
    with open(path, "rb") as f:
        sig = f.read(8)
        if sig != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError(f"Invalid PNG signature in {path}")
        length, ctype = struct.unpack(">I4s", f.read(8))
        if ctype != b"IHDR" or length != 13:
            raise RuntimeError(f"Invalid IHDR in {path}")
        w, h, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", f.read(13))
    if bit_depth != 8 or color_type != 6:
        raise RuntimeError(f"Expected 8-bit RGBA PNG in {path}, got bit_depth={bit_depth} color_type={color_type}")
    return w, h


def clone_sources(work_dir):
    crawl_dir = os.path.join(work_dir, "crawl")
    tiles_dir = os.path.join(work_dir, "tiles")
    subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", CRAWL_TAG, "--filter=blob:none", "--sparse", CRAWL_REPO, crawl_dir],
        check=True,
    )
    subprocess.run(["git", "-C", crawl_dir, "sparse-checkout", "set", "crawl-ref/source/rltiles"], check=True)
    subprocess.run(["git", "clone", "--depth", "1", TILES_REPO, tiles_dir], check=True)
    return crawl_dir, tiles_dir


def main():
    ap = argparse.ArgumentParser(description="Ingest DCSS 0.35.0 CC0 32x32 tiles and build CrawlBand atlases + 100% PRF.")
    ap.add_argument("--crawl-dir", help="Existing local clone of crawl/crawl@0.35.0")
    ap.add_argument("--tiles-dir", help="Existing local clone of crawl/tiles")
    ap.add_argument("--repo-root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--keep-tmp", action="store_true", help="Keep temporary clone directory if created")
    ap.add_argument("--remap-only", action="store_true", help="Regenerate lib/pref/tiles-dcss32.prf from existing tiles_index.txt")
    args = ap.parse_args()

    repo_root = os.path.abspath(args.repo_root)
    out_dir = os.path.join(repo_root, "lib", "xtra", "dcss32")
    prf_path = os.path.join(repo_root, "lib", "pref", "tiles-dcss32.prf")
    index_path = os.path.join(out_dir, "tiles_index.txt")

    if args.remap_only:
        index_map = {}
        with open(index_path, "r", encoding="ascii") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                key, aid, col, row = s.split()
                index_map[key] = (int(aid), int(col), int(row))
        edit_dir = os.path.join(repo_root, "lib", "edit")
        feats = parse_edit_file(os.path.join(edit_dir, "f_info.txt"), "f")
        objs = [x for x in parse_edit_file(os.path.join(edit_dir, "k_info.txt"), "k") if x["tval"] is not None]
        mons = parse_edit_file(os.path.join(edit_dir, "r_info.txt"), "r")
        duns = parse_edit_file(os.path.join(edit_dir, "d_info.txt"), "d")
        races = parse_races(os.path.join(repo_root, "src", "defines.h"))
        dngn_keys = [k for k in index_map if k.startswith("dngn/")]
        mon_keys = [k for k in index_map if k.startswith("mon/")]
        item_keys = [k for k in index_map if k.startswith("item/")]
        player_keys = [k for k in index_map if k.startswith("player/")]
        mon_tokens = build_token_index(mon_keys)
        item_tokens = build_token_index(item_keys)
        prf_lines = [
            "# CrawlBand 100% DCSS 0.35.0 CC0 32x32 Tile Mapping",
            "# Generated by scripts/ingest_dcss_tiles.py (pure ASCII)",
            "# Formats:",
            "#   F:<feat_id>:<tile_key>:<tint_hex>",
            "#   K:<tval>:<sval>:<tile_key>:<tint_hex>",
            "#   R:<r_idx>:<tile_key>:<tint_hex>",
            "#   P:<race_id>:<tile_key>:<tint_hex>",
            "#   B:<dun_id>:<floor_key>:<wall_key>:<floor_tint>:<wall_tint>",
            "",
            "# --- Terrain Features (f_info.txt) ---",
        ]
        for feat in feats:
            key, tint = map_feature(feat, dngn_keys)
            assert key in index_map, f"Missing feat key {key}"
            prf_lines.append(f"F:{feat['id']}:{key}:{tint}")
        prf_lines.append("")
        prf_lines.append("# --- Base Objects (k_info.txt) ---")
        for obj in objs:
            key, tint = map_object(obj, item_tokens, item_keys)
            assert key in index_map, f"Missing item key {key}"
            prf_lines.append(f"K:{obj['tval']}:{obj['sval']}:{key}:{tint}")
        prf_lines.append("")
        prf_lines.append("# --- Monsters (r_info.txt) ---")
        for mon in mons:
            key, tint = map_monster(mon, mon_tokens, mon_keys, item_keys)
            assert key in index_map, f"Missing monster key {key}"
            prf_lines.append(f"R:{mon['id']}:{key}:{tint}")
        prf_lines.append("")
        prf_lines.append("# --- Player Races (defines.h MAX_RACES=74) ---")
        for rid, rname in races:
            key, tint = map_player_race(rid, rname, player_keys, mon_keys)
            assert key in index_map, f"Missing race key {key}"
            prf_lines.append(f"P:{rid}:{key}:{tint}")
        prf_lines.append("")
        prf_lines.append("# --- Dungeon Branch Themes (d_info.txt) ---")
        for dun in duns:
            fk, wk, ft, wt = map_dungeon_branch(dun)
            assert fk in index_map and wk in index_map, f"Missing branch keys {fk}, {wk}"
            prf_lines.append(f"B:{dun['id']}:{fk}:{wk}:{ft}:{wt}")
        with open(prf_path, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(prf_lines) + "\n")
        manifest_path = os.path.join(out_dir, "manifest.json")
        if os.path.isfile(manifest_path):
            with open(manifest_path, "r", encoding="ascii") as mf:
                manifest = json.load(mf)
            manifest["coverage"] = {
                "features": len(feats),
                "objects": len(objs),
                "monsters": len(mons) - 1,
                "monster_records_including_zero": len(mons),
                "races": len(races),
                "dungeons": len(duns) - 1,
                "branch_records_including_wilderness": len(duns),
            }
            with open(manifest_path, "w", encoding="ascii", newline="\n") as mf:
                json.dump(manifest, mf, indent=2)
                mf.write("\n")
        print(f"[remap-only] Wrote {prf_path}: F={len(feats)}, K={len(objs)}, R={len(mons)}, P={len(races)}, B={len(duns)}")
        return

    magick_bin = find_magick()

    tmp_dir = None
    try:
        if args.crawl_dir and args.tiles_dir:
            crawl_dir = args.crawl_dir
            tiles_dir = args.tiles_dir
        else:
            tmp_dir = tempfile.mkdtemp(prefix="crawlband_dcss_ingest_")
            crawl_dir, tiles_dir = clone_sources(tmp_dir)

        rltiles_dir = os.path.join(crawl_dir, "crawl-ref", "source", "rltiles")
        unknown_set = load_unknown_license_set(tiles_dir)
        total_scanned, excluded_files, safe_files = scan_rltiles(rltiles_dir, unknown_set)

        print(f"[audit] Scanned {total_scanned} active PNGs in crawl@{CRAWL_TAG}")
        print(f"[audit] Excluded {len(excluded_files)} files listed in TILES_UNDER_UNKNOWN_LICENSE.md")
        print(f"[audit] Safe CC0 candidate pool: {len(safe_files)} PNGs")

        # Curate all 5 atlases
        atlas_specs = [
            (0, "atlas_dngn.png", curate_dngn_atlas(safe_files)),
            (1, "atlas_mon.png", curate_mon_atlas(safe_files)),
            (2, "atlas_item.png", curate_item_atlas(safe_files)),
            (3, "atlas_player.png", curate_player_atlas(safe_files)),
            (4, "atlas_misc.png", curate_misc_atlas(safe_files)),
        ]

        os.makedirs(out_dir, exist_ok=True)
        index_lines = [
            "# CrawlBand DCSS 0.35.0 CC0 32x32 Tile Atlas Index",
            "# Format: <key> <atlas_id> <col> <row>",
            "# Atlases: 0=atlas_dngn.png 1=atlas_mon.png 2=atlas_item.png 3=atlas_player.png 4=atlas_misc.png",
            "",
        ]
        index_map = {}  # key -> (atlas_id, col, row)
        atlas_meta = []
        used_sources = set()

        for aid, fname, entries in atlas_specs:
            # Double-check zero unknown-license leakage
            for key, src_abs in entries:
                bn = os.path.basename(src_abs)
                if bn in unknown_set:
                    raise RuntimeError(f"LICENSE VIOLATION: {src_abs} is in TILES_UNDER_UNKNOWN_LICENSE.md!")
                used_sources.add(os.path.relpath(src_abs, rltiles_dir).replace("\\", "/"))

            out_png = os.path.join(out_dir, fname)
            w, h, cols, rows, placed = build_atlas(magick_bin, out_png, entries)
            vw, vh = verify_png_header(out_png)
            assert (vw, vh) == (w, h)
            fsize = os.path.getsize(out_png)
            print(f"[atlas {aid}] {fname}: {len(entries)} tiles -> {w}x{h} ({cols}x{rows}), {fsize/1024:.1f} KiB")
            atlas_meta.append({
                "atlas_id": aid,
                "file": fname,
                "tile_count": len(entries),
                "width": w,
                "height": h,
                "cols": cols,
                "rows": rows,
                "bytes": fsize,
            })
            for key, col, row in placed:
                if key in index_map:
                    raise RuntimeError(f"Duplicate tile key: {key}")
                index_map[key] = (aid, col, row)
                index_lines.append(f"{key} {aid} {col} {row}")

        index_path = os.path.join(out_dir, "tiles_index.txt")
        with open(index_path, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(index_lines) + "\n")

        # Parse CrawlBand edit files & races
        edit_dir = os.path.join(repo_root, "lib", "edit")
        feats = parse_edit_file(os.path.join(edit_dir, "f_info.txt"), "f")
        objs = [x for x in parse_edit_file(os.path.join(edit_dir, "k_info.txt"), "k") if x["tval"] is not None]
        mons = parse_edit_file(os.path.join(edit_dir, "r_info.txt"), "r")
        duns = parse_edit_file(os.path.join(edit_dir, "d_info.txt"), "d")
        races = parse_races(os.path.join(repo_root, "src", "defines.h"))

        dngn_keys = [k for k in index_map if k.startswith("dngn/")]
        mon_keys = [k for k in index_map if k.startswith("mon/")]
        item_keys = [k for k in index_map if k.startswith("item/")]
        player_keys = [k for k in index_map if k.startswith("player/")]
        mon_tokens = build_token_index(mon_keys)
        item_tokens = build_token_index(item_keys)

        prf_lines = [
            "# CrawlBand 100% DCSS 0.35.0 CC0 32x32 Tile Mapping",
            "# Generated by scripts/ingest_dcss_tiles.py (pure ASCII)",
            "# Formats:",
            "#   F:<feat_id>:<tile_key>:<tint_hex>",
            "#   K:<tval>:<sval>:<tile_key>:<tint_hex>",
            "#   R:<r_idx>:<tile_key>:<tint_hex>",
            "#   P:<race_id>:<tile_key>:<tint_hex>",
            "#   B:<dun_id>:<floor_key>:<wall_key>:<floor_tint>:<wall_tint>",
            "",
            "# --- Terrain Features (f_info.txt) ---",
        ]
        for feat in feats:
            key, tint = map_feature(feat, dngn_keys)
            assert key in index_map, f"Missing feat key {key}"
            prf_lines.append(f"F:{feat['id']}:{key}:{tint}")

        prf_lines.append("")
        prf_lines.append("# --- Base Objects (k_info.txt) ---")
        seen_ts = set()
        for obj in objs:
            ts = (obj["tval"], obj["sval"])
            assert ts not in seen_ts, f"Duplicate (tval, sval): {ts}"
            seen_ts.add(ts)
            key, tint = map_object(obj, item_tokens, item_keys)
            assert key in index_map, f"Missing item key {key}"
            prf_lines.append(f"K:{obj['tval']}:{obj['sval']}:{key}:{tint}")

        prf_lines.append("")
        prf_lines.append("# --- Monsters (r_info.txt) ---")
        for mon in mons:
            key, tint = map_monster(mon, mon_tokens, mon_keys, item_keys)
            assert key in index_map, f"Missing monster key {key}"
            prf_lines.append(f"R:{mon['id']}:{key}:{tint}")

        prf_lines.append("")
        prf_lines.append("# --- Player Races (defines.h MAX_RACES=74) ---")
        for rid, rname in races:
            key, tint = map_player_race(rid, rname, player_keys, mon_keys)
            assert key in index_map, f"Missing race key {key}"
            prf_lines.append(f"P:{rid}:{key}:{tint}")

        prf_lines.append("")
        prf_lines.append("# --- Dungeon Branch Themes (d_info.txt) ---")
        for dun in duns:
            fk, wk, ft, wt = map_dungeon_branch(dun)
            assert fk in index_map and wk in index_map, f"Missing branch keys {fk}, {wk}"
            prf_lines.append(f"B:{dun['id']}:{fk}:{wk}:{ft}:{wt}")

        os.makedirs(os.path.dirname(prf_path), exist_ok=True)
        with open(prf_path, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(prf_lines) + "\n")

        # Write manifest.json
        total_atlas_bytes = sum(a["bytes"] for a in atlas_meta)
        manifest = {
            "source_repo": CRAWL_REPO,
            "source_tag": CRAWL_TAG,
            "audit_repo": TILES_REPO,
            "license": "CC0-1.0",
            "tile_size": TILE_SIZE,
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "audit": {
                "total_active_pngs_scanned": total_scanned,
                "unknown_license_list_entries": len(unknown_set),
                "excluded_from_scan": len(excluded_files),
                "safe_cc0_pool": len(safe_files),
                "packed_unique_tiles": len(index_map),
                "excluded_files_used": 0,
            },
            "atlases": atlas_meta,
            "total_atlas_bytes": total_atlas_bytes,
            "coverage": {
                "features": len(feats),
                "objects": len(objs),
                "monsters": len(mons) - 1,  # excludes dummy id 0
                "monster_records_including_zero": len(mons),
                "races": len(races),
                "dungeons": len(duns) - 1,  # excludes id 0 Wilderness
                "branch_records_including_wilderness": len(duns),
            },
        }
        manifest_path = os.path.join(out_dir, "manifest.json")
        with open(manifest_path, "w", encoding="ascii", newline="\n") as f:
            json.dump(manifest, f, indent=2)
            f.write("\n")

        # Write LICENSE-CC0.txt
        license_txt = f"""CrawlBand DCSS 0.35.0 32x32 Tileset -- CC0 1.0 Public Domain Notice
===================================================================

Source:
  Dungeon Crawl Stone Soup (https://github.com/crawl/crawl), tag {CRAWL_TAG}
  Directory: crawl-ref/source/rltiles/
  License Audit: https://github.com/crawl/tiles (TILES_UNDER_UNKNOWN_LICENSE.md)

License:
  All {len(index_map)} tile sprites packed into atlas_dngn.png, atlas_mon.png,
  atlas_item.png, atlas_player.png, and atlas_misc.png are derived strictly
  from the CC0 1.0 Universal (Public Domain Dedication) subset of DCSS rltiles.

  CC0 1.0 Universal Legal Code:
    https://creativecommons.org/publicdomain/zero/1.0/

Audit Summary (reproducible via scripts/ingest_dcss_tiles.py):
  - Active PNGs scanned in crawl@{CRAWL_TAG}: {total_scanned}
  - Files excluded via TILES_UNDER_UNKNOWN_LICENSE.md: {len(excluded_files)}
  - Verified CC0 candidate pool: {len(safe_files)}
  - Curated 32x32 tiles packed into CrawlBand atlases: {len(index_map)}
  - Excluded / unclear-license files included: 0

Attribution & Gratitude:
  While CC0 1.0 requires no attribution, CrawlBand gratefully acknowledges the
  RLTiles project (http://rltiles.sourceforge.net/) and the Dungeon Crawl Stone
  Soup artists listed in https://github.com/crawl/tiles/blob/master/ARTISTS.md.
"""
        license_path = os.path.join(out_dir, "LICENSE-CC0.txt")
        with open(license_path, "w", encoding="ascii", newline="\n") as f:
            f.write(license_txt)

        print(f"[done] Packed {len(index_map)} CC0 tiles ({total_atlas_bytes/1024/1024:.2f} MiB total)")
        print(f"[done] 100% coverage PRF: F={len(feats)}, K={len(objs)}, R={len(mons)} (1..1394+0), P={len(races)}, B={len(duns)}")
    finally:
        if tmp_dir and not args.keep_tmp:
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
