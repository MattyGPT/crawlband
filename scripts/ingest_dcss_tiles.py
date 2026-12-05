#!/usr/bin/env python3
"""
CrawlBand DCSS 0.35.0 CC0 + Custom Bespoke 32x32 Tile Ingestion & 100% Mapping Generator.

Reproducibly fetches crawl/crawl@0.35.0 (rltiles/) and crawl/tiles (CC0 audit
exclusion list), strictly excludes every tile listed in
TILES_UNDER_UNKNOWN_LICENSE.md, packs 5 DCSS CC0 32x32 RGBA PNG atlases plus
Atlas 5 (atlas_custom.png from lib/xtra/dcss32/custom/*.png) into
lib/xtra/dcss32/, and generates 100%-coverage mappings (F:, K:, A:, R:, P:, B:)
in lib/pref/tiles-dcss32.prf.

Modes:
  default                  Full clone of crawl@0.35.0 + crawl/tiles -> pack all 6 atlases + PRF
  --repack-custom-and-remap  Preserve Atlases 0..4, pack Atlas 5 (atlas_custom.png), rebuild tiles_index.txt, manifest.json, LICENSE-CC0.txt, and tiles-dcss32.prf
  --remap-only             Rebuild tiles-dcss32.prf + manifest coverage from existing tiles_index.txt

Requires: python3, git (full mode), ImageMagick (magick or convert).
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

STOP_WORDS = {
    "the", "of", "and", "a", "an", "in", "on", "to", "for", "from", "with", "s",
    "master", "greater", "lesser", "grand", "high", "low", "big", "small", "minor",
    "major", "elder", "young", "baby", "mature", "ancient", "old", "new", "royal",
    "giant", "great", "huge", "large", "tiny", "little", "miniature",
    "king", "queen", "lord", "lady", "prince", "princess", "captain", "guard",
    "warrior", "mage", "priest", "shaman", "archer", "knight", "champion",
}

# Composable Panlord pieces and wooden mannequins must NEVER be matched as standalone monsters
EXCLUDED_MON_PREFIXES = (
    "mon/panlord_demon_head_",
    "mon/panlord_demon_body_",
    "mon/panlord_demon_wings_",
    "mon/nonliving_mannequin_",
    "mon/statues_overlay_",
)

# Helper alias map for Tier 2 custom sprites (supports flexible stem naming from custom/*.png)
CUSTOM_ALIASES = {
    "beholder": ["custom/beholder"],
    "sentient_ring": ["custom/sentient_ring", "custom/ring"],
    "quylthulg": ["custom/quylthulg"],
    "xorn": ["custom/xorn"],
    "chest_mimic": ["custom/chest_mimic", "custom/mimic"],
    "filthy_rag": ["custom/filthy_rag"],
    "tonberry": ["custom/tonberry"],
    "unicorn_of_order": ["custom/unicorn_of_order", "custom/unicorn"],
    "morgoth": ["custom/morgoth"],
    "mirror_crystal": ["custom/mirror_crystal", "custom/arcane_mirror", "custom/mirror"],
    "android": ["custom/android"],
    "kutar": ["custom/kutar"],
    "cerberus": ["custom/cerberus"],
    "horse": ["custom/horse"],
    "dungeon_cat": ["custom/dungeon_cat", "custom/cat"],
    "sparrow": ["custom/sparrow"],
    "mushroom": ["custom/mushroom_item", "custom/mushroom"],
    "harp": ["custom/harp"],
    "flute": ["custom/flute"],
    "kabuto": ["custom/kabuto"],
    "space_suit": ["custom/space_suit", "custom/spacesuit"],
    "hand_of_vecna": ["custom/hand_of_vecna"],
    "nunchaku": ["custom/nunchaku"],
    "dragon_wings": ["custom/dragon_wings_cloak", "custom/dragon_wings"],
    "cyberdemon": ["custom/cyberdemon"],
    "godzilla": ["custom/godzilla"],
    "curtain": ["custom/curtain", "custom/velvet_curtain"],
    "trapdoor": ["custom/trapdoor", "custom/hinged_trapdoor"],
}


def prefer(index_map, custom_name, fallback_key):
    """Return custom/* key if present in index_map, else verified Tier 1 fallback_key."""
    for cand in CUSTOM_ALIASES.get(custom_name, [f"custom/{custom_name}"]):
        if cand in index_map:
            return cand
    return fallback_key


def slugify(text):
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s or "tile"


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
        raw[y * (stride + 1)] = 0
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
    total_scanned = 0
    excluded_files = []
    safe_files = {}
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


def curate_custom_atlas(custom_dir):
    """Collect sorted bespoke 32x32 CC0 PNGs from lib/xtra/dcss32/custom/."""
    if not os.path.isdir(custom_dir):
        return []
    entries = []
    for fn in sorted(os.listdir(custom_dir)):
        if not fn.endswith(".png"):
            continue
        stem = slugify(os.path.splitext(fn)[0])
        key = f"custom/{stem}"[:60]
        entries.append((key, os.path.join(custom_dir, fn)))
    return entries


def pick_existing(safe_files, candidates, fallback=None):
    for c in candidates:
        if c in safe_files:
            return c
    if fallback and fallback in safe_files:
        return fallback
    raise KeyError(f"None of candidate CC0 tiles found: {candidates}")


def parse_edit_file(path, mode):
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
                    "id": rid, "name": name, "d_char": " ", "d_attr": "w",
                    "tval": None, "sval": None, "flags": set(),
                }
                records.append(cur)
            elif cur is None:
                continue
            elif line.startswith("G:"):
                parts = line.split(":")
                if len(parts) >= 3:
                    cur["d_char"] = parts[1]
                    cur["d_attr"] = parts[2]
            elif mode in ("k", "a") and line.startswith("I:"):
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
                if (
                    not name.startswith("RACE_IS_")
                    and not name.startswith("RACE_NO_")
                    and name not in ("RACE_DEMI_TALENT", "RACE_NIGHT_START", "RACE_EATS_DEVICES")
                ):
                    races.append((rid, name))
    races.sort()
    return races


def curate_dngn_atlas(safe_files):
    named = {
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
        "dngn/door_closed": ["dngn/doors/closed_door.png"],
        "dngn/door_open": ["dngn/doors/open_door.png"],
        "dngn/door_broken": ["dngn/doors/broken_door.png"],
        "dngn/door_locked": ["dngn/doors/closed_door_crypt.png", "dngn/doors/closed_door.png"],
        "dngn/door_glass_closed": ["dngn/doors/closed_clear_door.png", "dngn/doors/closed_door.png"],
        "dngn/door_glass_open": ["dngn/doors/open_clear_door.png", "dngn/doors/open_door.png"],
        "dngn/door_glass_broken": ["dngn/doors/broken_clear_door.png", "dngn/doors/broken_door.png"],
        "dngn/gate_closed": ["dngn/doors/gate_closed_middle.png", "dngn/doors/closed_door.png"],
        "dngn/gate_open": ["dngn/doors/gate_open_middle.png", "dngn/doors/open_door.png"],
        "dngn/stair_up": ["dngn/gateways/stone_stairs_up.png"],
        "dngn/stair_down": ["dngn/gateways/stone_stairs_down.png"],
        "dngn/shaft_up": ["dngn/gateways/escape_hatch_up.png", "dngn/gateways/metal_stairs_up.png"],
        "dngn/shaft_down": ["dngn/gateways/escape_hatch_down.png", "dngn/gateways/metal_stairs_down.png"],
        "dngn/portal_quest": ["dngn/gateways/bazaar_portal.png", "dngn/gateways/enter_depths.png"],
        "dngn/portal_dungeon": ["dngn/gateways/enter_depths.png", "dngn/gateways/enter_lair.png"],
        "dngn/portal_town": ["dngn/gateways/bailey_portal.png", "dngn/gateways/enter_elf.png"],
        "dngn/portal_arena": ["dngn/gateways/enter_orc.png", "dngn/gateways/bazaar_portal.png"],
        "dngn/water_shallow": ["dngn/water/shallow_water.png", "dngn/water/shallow_water2.png"],
        "dngn/water_deep": ["dngn/water/deep_water.png", "dngn/water/deep_water2.png"],
        "dngn/water_murky": ["dngn/water/deep_water_murky.png", "dngn/water/toxic_bog1.png"],
        "dngn/lava_shallow": ["dngn/floor/lava00.png"],
        "dngn/lava_deep": ["dngn/floor/lava01.png", "dngn/floor/lava00.png"],
        "dngn/waste_shallow": ["dngn/water/toxic_bog1.png", "dngn/floor/acidic_floor0.png"],
        "dngn/waste_deep": ["dngn/water/toxic_bog2.png", "dngn/water/toxic_bog1.png"],
        "dngn/tree": ["dngn/trees/tree3.png", "dngn/trees/tree4.png"],
        "dngn/tree_snow": ["dngn/trees/tree_dead1.png", "dngn/trees/tree3.png"],
        "dngn/tree_mangrove": ["dngn/trees/mangrove1.png", "dngn/trees/tree3.png"],
        "dngn/brake": ["dngn/trees/mangrove2.png", "dngn/trees/tree5.png"],
        "dngn/trap_generic": ["dngn/traps/bolt.png", "dngn/traps/alarm.png"],
        "dngn/trap_alarm": ["dngn/traps/alarm.png"],
        "dngn/trap_pit": ["dngn/traps/shaft.png", "dngn/floor/mystic_chasm0.png"],
        "dngn/trap_teleport": ["dngn/traps/archmage.png", "dngn/traps/binding_sigil.png"],
        "dngn/trap_curse": ["dngn/traps/devourer.png", "dngn/traps/binding_sigil.png"],
        "dngn/trap_web": ["dngn/traps/cobweb_none_0.png", "dngn/traps/cobweb_NESW.png"],
        "dngn/glyph": ["dngn/traps/binding_sigil.png", "dngn/floor/runelight0.png"],
        "dngn/mirror": ["dngn/vaults/golden_statue_1.png", "dngn/floor/runelight0.png"],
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
    return [(k, safe_files[pick_existing(safe_files, cands)]) for k, cands in named.items()]


def curate_mon_atlas(safe_files):
    mon_files = sorted(
        rel for rel in safe_files
        if rel.startswith("mon/")
        and not rel.startswith("mon/tentacles/")
        and not rel.startswith("mon/fungi_plants/mold_glowing")
    )
    entries = []
    seen_stems = set()
    for rel in mon_files:
        parts = rel.split("/")
        subdir = parts[1] if len(parts) > 2 else "misc"
        stem = os.path.splitext(parts[-1])[0]
        base_stem = re.sub(r"[_-]?\d+$", "", stem)
        if (subdir, base_stem) in seen_stems and re.search(r"\d+$", stem):
            continue
        seen_stems.add((subdir, base_stem))
        key = f"mon/{slugify(subdir)}_{slugify(stem)}" if subdir != "misc" else f"mon/{slugify(stem)}"
        key = key[:60]
        if any(k == key for k, _ in entries):
            continue
        entries.append((key, safe_files[rel]))
    return entries


def curate_item_atlas(safe_files):
    item_files = sorted(rel for rel in safe_files if rel.startswith("item/"))
    entries = []
    seen_stems = set()
    for rel in item_files:
        parts = rel.split("/")
        subdir = parts[1] if len(parts) > 2 else "misc"
        stem = os.path.splitext(parts[-1])[0]
        base_stem = re.sub(r"[_-]?\d+$", "", stem)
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
    canonical = {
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
    return [(k, safe_files[pick_existing(safe_files, cands)]) for k, cands in canonical.items()]


def curate_misc_atlas(safe_files):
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
        "misc/dazed": ["misc/icons/dazed.png"],
        "misc/mute": ["misc/icons/mute.png"],
        "misc/corroded": ["misc/icons/corroded.png"],
        "misc/berserk": ["misc/icons/frenzied.png"],
        "misc/petrified": ["misc/icons/petrified.png"],
        "misc/threat_easy": ["misc/monster_threat_easy.png", "misc/cursor_green.png"],
        "misc/threat_tough": ["misc/monster_threat_tough.png", "misc/cursor.png"],
        "misc/threat_nasty": ["misc/monster_threat_nasty.png", "misc/cursor_red.png"],
    }
    return [(k, safe_files[pick_existing(safe_files, cands)]) for k, cands in canonical.items()]


def map_feature(feat, index_map):
    name = feat["name"].upper()
    attr = feat["d_attr"]

    if name == "NONE":
        return "dngn/floor_void", "FFFFFF"
    # Check TRAP / INVIS BEFORE DOOR so TRAP_TRAPDOOR never becomes a wall door!
    if name in ("INVIS", "UNDETECTED"):
        return "dngn/floor_stone", "FFFFFF"
    if "TRAPDOOR" in name:
        return prefer(index_map, "trapdoor", "dngn/trap_pit"), "FFFFFF"
    if "TRAP" in name or name == "SHADOW_ZAP":
        if "PIT" in name:
            return "dngn/trap_pit", "FFFFFF"
        if "ALARM" in name:
            return "dngn/trap_alarm", "FFFFFF"
        if "TELEPORT" in name or "OPEN" in name:
            return "dngn/trap_teleport", "FFFFFF"
        if "CURSE" in name or "ARMAGEDDON" in name:
            return "dngn/trap_curse", "FFFFFF"
        return "dngn/trap_generic", ATTR_TINT.get(attr, "FFFFFF")
    if "MIRROR" in name:
        return prefer(index_map, "mirror_crystal", "item/misc_phantom_mirror"), "FFFFFF"
    if "CURTAIN" in name:
        if "OPEN" in name:
            return "dngn/door_open", "B86088"
        return prefer(index_map, "curtain", "dngn/door_closed"), "FFFFFF"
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
    if "PATTERN" in name:
        return "dngn/floor_rune", ATTR_TINT.get(attr, "FFFFFF")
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
        return prefer(index_map, "player_home", "dngn/shop_home"), "FFFFFF"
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
    return "dngn/floor_stone", "FFFFFF"


def map_dungeon_branch(dun):
    """Spread all 43 dungeons cleanly across distinct DCSS floor+wall palettes (Section 5F)."""
    did = dun["id"]
    explicit = {
        0:  ("dngn/floor_grass",      "dngn/wall_mountain",  "FFFFFF", "FFFFFF"),  # Wilderness
        1:  ("dngn/floor_stone",      "dngn/wall_granite",   "FFFFFF", "FFFFFF"),  # Angband
        2:  ("dngn/floor_cobble",     "dngn/wall_vault",     "FFFFFF", "FFFFFF"),  # Camelot
        3:  ("dngn/floor_pebble",     "dngn/wall_orc",       "FFFFFF", "FFFFFF"),  # Orc cave
        4:  ("dngn/floor_depthstone", "dngn/wall_sandstone", "FFFFFF", "FFFFFF"),  # Labyrinth
        5:  ("dngn/floor_cobalt",     "dngn/wall_magma",     "FFFFFF", "FFFFFF"),  # Dragon's lair
        6:  ("dngn/floor_crypt",      "dngn/wall_catacomb",  "FFFFFF", "FFFFFF"),  # Graveyard
        7:  ("dngn/floor_grass",      "dngn/wall_vines",     "FFFFFF", "FFFFFF"),  # Witch Wood
        8:  ("dngn/floor_cobalt",     "dngn/wall_magma",     "FFB090", "FFFFFF"),  # Volcano
        9:  ("dngn/floor_cobalt",     "dngn/wall_hell",      "FF9880", "FFFFFF"),  # Hell
        10: ("dngn/floor_marble",     "dngn/wall_silver",    "FFFFFF", "FFFFFF"),  # Heaven
        11: ("dngn/floor_limestone",  "dngn/wall_cobalt",    "B8E4FF", "FFFFFF"),  # Numenor
        12: ("dngn/floor_cobble",     "dngn/wall_stone",     "FFFFFF", "FFFFFF"),  # Castle
        13: ("dngn/floor_bog",        "dngn/wall_snake",     "FFFFFF", "FFFFFF"),  # R'lyeh
        14: ("dngn/floor_snow",       "dngn/wall_mountain",  "FFFFFF", "FFFFFF"),  # Eyrie
        15: ("dngn/floor_dirt",       "dngn/wall_stone",     "FFFFFF", "FFFFFF"),  # Mine
        16: ("dngn/floor_crystal",    "dngn/wall_silver",    "D0D8E8", "FFFFFF"),  # Anti-magic cave
        17: ("dngn/floor_rune",       "dngn/wall_abyss",     "FFFFFF", "FFFFFF"),  # Anti-melee cave
        18: ("dngn/floor_acid",       "dngn/wall_slime",     "FFFFFF", "FFFFFF"),  # Chameleon cave
        19: ("dngn/floor_bmaus",      "dngn/wall_dark",      "FFFFFF", "FFFFFF"),  # Dark cave
        20: ("dngn/floor_crystal",    "dngn/wall_crystal",   "FFFFFF", "FFFFFF"),  # Crystal castle
        21: ("dngn/floor_swamp",      "dngn/wall_slime",     "FFFFFF", "FFFFFF"),  # Icky cave
        22: ("dngn/floor_marble",     "dngn/wall_marble",    "FFFFFF", "FFFFFF"),  # Mount Olympus
        23: ("dngn/floor_pebble",     "dngn/wall_vein_gold", "FFFFFF", "FFFFFF"),  # Lonely Mountain
        24: ("dngn/floor_pebble",     "dngn/wall_lair",      "FFFFFF", "FFFFFF"),  # Giant's Hall
        25: ("dngn/floor_blade",      "dngn/wall_sandstone", "FFFFFF", "FFFFFF"),  # Arena
        26: ("dngn/floor_dirt",       "dngn/wall_lair",      "FFFFFF", "FFFFFF"),  # Random Forest
        27: ("dngn/floor_pebble",     "dngn/wall_hell",      "FFA080", "FFFFFF"),  # Random Volcano
        28: ("dngn/floor_depthstone", "dngn/wall_mountain",  "FFFFFF", "FFFFFF"),  # Random Mountain
        29: ("dngn/floor_limestone",  "dngn/wall_cobalt",    "98D8FF", "FFFFFF"),  # Random Sea
        30: ("dngn/floor_dirt",       "dngn/wall_gulch",     "FFFFFF", "FFFFFF"),  # Warrens
        31: ("dngn/floor_cobble",     "dngn/wall_dark",      "FFFFFF", "FFFFFF"),  # Hideout
        32: ("dngn/floor_blade",      "dngn/wall_crypt",     "FFFFFF", "FFFFFF"),  # Battlefield
        33: ("dngn/floor_swamp",      "dngn/wall_cobalt",    "B8E4FF", "FFFFFF"),  # Tidal cave
        34: ("dngn/floor_crypt",      "dngn/wall_tomb",      "FFFFFF", "FFFFFF"),  # Pyramidal mound
        35: ("dngn/floor_flower",     "dngn/wall_vines",     "FFFFFF", "FFFFFF"),  # Plains of Oz
        36: ("dngn/floor_pebble",     "dngn/wall_gulch",     "FFFFFF", "FFFFFF"),  # Troll cave
        37: ("dngn/floor_acid",       "dngn/wall_dark",      "FFFFFF", "FFFFFF"),  # Disaster area
        38: ("dngn/floor_ice",        "dngn/wall_ice",       "FFFFFF", "FFFFFF"),  # Snow castle
        39: ("dngn/floor_pedestal",   "dngn/wall_vault",     "FFFFFF", "FFFFFF"),  # Asgard
        40: ("dngn/floor_depthstone", "dngn/wall_orc",       "FFFFFF", "FFFFFF"),  # Man cave
        41: ("dngn/floor_crystal",    "dngn/wall_cobalt",    "80E0FF", "FFFFFF"),  # Atlantis
        42: ("dngn/floor_pedestal",   "dngn/wall_spider",    "FFFFFF", "FFFFFF"),  # Mystery cave
        43: ("dngn/floor_rune",       "dngn/wall_marble",    "FFFFFF", "FFFFFF"),  # Mount Meru
    }
    return explicit.get(did, ("dngn/floor_stone", "dngn/wall_granite", "FFFFFF", "FFFFFF"))


def build_token_index(keys, exclude_prefixes=()):
    idx = {}
    for k in keys:
        if any(k.startswith(p) for p in exclude_prefixes):
            continue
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


# Distinct full-size 32x32 potion & scroll color pools (NEVER *_i_* corner overlays!)
POTION_COLORS = [
    "item/potion_ruby", "item/potion_emerald", "item/potion_brilliant_blue",
    "item/potion_golden", "item/potion_cyan", "item/potion_magenta",
    "item/potion_silver", "item/potion_white", "item/potion_orange",
    "item/potion_purple_red", "item/potion_yellow", "item/potion_pink",
    "item/potion_sky_blue", "item/potion_bubbly", "item/potion_effervescent",
    "item/potion_fizzy", "item/potion_dark", "item/potion_cloudy",
    "item/potion_brown", "item/potion_murky", "item/potion_black",
]
SCROLL_COLORS = [
    "item/scroll_scroll", "item/scroll_scroll_blue", "item/scroll_scroll_red",
    "item/scroll_scroll_green", "item/scroll_scroll_purple", "item/scroll_scroll_yellow",
    "item/scroll_scroll_cyan", "item/scroll_scroll_brown", "item/scroll_scroll_grey",
]
SPELLBOOK_BY_TVAL = {
    90: "item/book_white",             # Life
    91: "item/book_dark_blue",         # Sorcery
    92: "item/book_dark_green",        # Nature
    93: "item/book_red",               # Chaos
    94: "item/book_book_of_the_dead",  # Death
    95: "item/book_purple",            # Trump
    96: "item/book_cyan",              # Arcane
    97: "item/book_bronze",            # Craft
    98: "item/book_magenta",           # Daemon
    99: "item/book_gold",              # Crusade
    101: "item/book_dark_gray",        # Necromancy
    102: "item/book_yellow",           # Armageddon / Music
    103: "item/book_pink",             # Music
    104: "item/book_turquoise",        # Hex
    105: "item/book_leather",          # Rage
    106: "item/book_silver",           # Burglary
    107: "item/book_orange",           # Law / Extra
}


def map_object(obj, item_tokens, item_keys_list, index_map):
    """Tier 1 + Tier 2 verified object mapper -- ZERO item/amulet_amethyst leaks!"""
    tval = obj["tval"]
    sval = obj["sval"]
    name = obj["name"]
    nl = name.lower()
    attr = obj["d_attr"]
    toks = tokenize(name)

    def safe_key(cands, hard_fallback="item/gold_01"):
        for c in cands:
            if c in index_map:
                return c
        return hard_fallback

    # --- WEAPONS ---
    if tval == 23:  # TV_SWORD
        if "blade" in nl and "chaos" in nl:
            return safe_key(["item/weapon_spwpn_sword_of_cerebov", "item/weapon_long_sword1"]), "FFFFFF"
        if "katana" in nl or "wakizashi" in nl or "ninjato" in nl:
            return safe_key(["item/weapon_urand_katana", "item/weapon_long_sword1"]), "FFFFFF"
        if "rapier" in nl or "sabre" in nl or "main gauche" in nl:
            return safe_key(["item/weapon_rapier1", "item/weapon_short_sword1"]), "FFFFFF"
        if "scimitar" in nl or "tulwar" in nl or "cutlass" in nl:
            return safe_key(["item/weapon_scimitar1", "item/weapon_long_sword1"]), "FFFFFF"
        if "falchion" in nl:
            return safe_key(["item/weapon_falchion1", "item/weapon_long_sword1"]), "FFFFFF"
        if "dagger" in nl or "knife" in nl or "stiletto" in nl or "dirk" in nl:
            return safe_key(["item/weapon_dagger", "item/weapon_quickblade1"]), "FFFFFF"
        if "great" in nl or "two-handed" in nl or "zweihander" in nl or "executioner" in nl or "claymore" in nl:
            return safe_key(["item/weapon_greatsword1", "item/weapon_double_sword"]), "FFFFFF"
        fb = safe_key(["item/weapon_long_sword1", "item/weapon_short_sword1"])
        k, _ = best_match(toks, ["item/weapon_"], item_tokens, fb, ["sword"])
        return k, "FFFFFF"

    if tval == 22:  # TV_POLEARM
        if "scythe" in nl:
            return safe_key(["item/weapon_scythe1", "item/weapon_halberd1"]), "FFFFFF"
        if "trident" in nl:
            return safe_key(["item/weapon_trident1", "item/weapon_spear1"]), "FFFFFF"
        if "glaive" in nl or "naginata" in nl:
            return safe_key(["item/weapon_glaive1", "item/weapon_halberd1"]), "FFFFFF"
        if "spear" in nl or "lance" in nl or "pike" in nl or "awl" in nl:
            return safe_key(["item/weapon_spear1", "item/weapon_halberd1"]), "FFFFFF"
        if "battle axe" in nl or "great axe" in nl or "lochaber" in nl:
            return safe_key(["item/weapon_battle_axe1", "item/weapon_broad_axe1"]), "FFFFFF"
        if "axe" in nl or "hatchet" in nl or "beaked" in nl:
            return safe_key(["item/weapon_hand_axe1", "item/weapon_broad_axe1"]), "FFFFFF"
        fb = safe_key(["item/weapon_halberd1", "item/weapon_spear1"])
        k, _ = best_match(toks, ["item/weapon_"], item_tokens, fb)
        return k, "FFFFFF"

    if tval == 21:  # TV_HAFTED
        if "nunchaku" in nl or "sansetsukon" in nl:
            return prefer(index_map, "nunchaku", safe_key(["item/weapon_flail1", "item/weapon_mace1"])), "FFFFFF"
        if "wizardstaff" in nl:
            return safe_key(["item/staff_staff_artefact1", "item/weapon_spwpn_wucad_mu"]), "FFFFFF"
        if "quarterstaff" in nl or "bo staff" in nl or "jo staff" in nl or "staff" in nl:
            return safe_key(["item/weapon_quarterstaff", "item/staff_staff00"]), "FFFFFF"
        if "morningstar" in nl:
            return safe_key(["item/weapon_morningstar1", "item/weapon_mace1"]), "FFFFFF"
        if "two-handed flail" in nl or "great flail" in nl:
            return safe_key(["item/weapon_dire_flail1", "item/weapon_flail1"]), "FFFFFF"
        if "flail" in nl or "ball-and-chain" in nl:
            return safe_key(["item/weapon_flail1", "item/weapon_morningstar1"]), "FFFFFF"
        if "hammer" in nl or "maul" in nl or "grond" in nl:
            return safe_key(["item/weapon_hammer1", "item/weapon_great_mace1"]), "FFFFFF"
        if "club" in nl or "cudgel" in nl:
            return safe_key(["item/weapon_club1", "item/weapon_giant_spiked_club"]), "FFFFFF"
        if "whip" in nl:
            return safe_key(["item/weapon_whip1", "item/weapon_mace1"]), "FFFFFF"
        fb = safe_key(["item/weapon_mace1", "item/weapon_great_mace1"])
        k, _ = best_match(toks, ["item/weapon_"], item_tokens, fb)
        return k, "FFFFFF"

    if tval == 20:  # TV_DIGGING
        return safe_key(["item/weapon_hand_axe1", "item/weapon_hammer1"]), "FFFFFF"

    if tval == 19:  # TV_BOW (includes Guns, Yumi, Harps, Flutes!)
        if "gun" in nl or "pistol" in nl or "rifle" in nl or "cannon" in nl:
            return safe_key(["item/weapon_hand_cannon", "item/weapon_arbalest1"]), "FFFFFF"
        if "harp" in nl:
            return prefer(index_map, "harp", safe_key(["item/misc_tambourine", "item/misc_horn"])), "FFFFFF"
        if "flute" in nl or "horn" in nl:
            return prefer(index_map, "flute", safe_key(["item/misc_horn", "item/misc_tambourine"])), "FFFFFF"
        if "sling" in nl:
            return safe_key(["item/weapon_sling1", "item/weapon_shortbow1"]), "FFFFFF"
        if "crossbow" in nl or "arbalest" in nl:
            return safe_key(["item/weapon_arbalest1", "item/weapon_hand_crossbow1"]), "FFFFFF"
        if "short bow" in nl:
            return safe_key(["item/weapon_shortbow1", "item/weapon_longbow1"]), "FFFFFF"
        return safe_key(["item/weapon_longbow1", "item/weapon_shortbow1"]), "FFFFFF"

    if tval == 16:  # TV_SHOT
        if "pebble" in nl or "stone" in nl:
            return safe_key(["item/weapon_stone", "item/weapon_sling_bullet1"]), "FFFFFF"
        return safe_key(["item/weapon_sling_bullet1", "item/weapon_stone"]), "FFFFFF"
    if tval == 17:  # TV_ARROW
        if "black" in nl or "seeker" in nl:
            return safe_key(["item/weapon_dart_d", "item/weapon_dart_a"]), "FFFFFF"
        if "mithril" in nl:
            return safe_key(["item/weapon_dart_c", "item/weapon_dart_a"]), "FFFFFF"
        return safe_key(["item/weapon_dart_a", "item/weapon_dart_t"]), "FFFFFF"
    if tval == 18:  # TV_BOLT
        if "seeker" in nl or "mithril" in nl:
            return safe_key(["item/weapon_dart_t", "item/weapon_dart_c"]), "FFFFFF"
        return safe_key(["item/weapon_dart_c", "item/weapon_dart_d"]), "FFFFFF"

    # --- ARMOR ---
    if tval == 38:  # TV_DRAG_ARMOR (10 dedicated DCSS DSM sprites!)
        dsm_map = [
            (("red", "fire", "chaos"), "item/armour_fire_dragon_armour"),
            (("white", "cold", "ice"), "item/armour_ice_dragon_armour"),
            (("blue", "elec", "storm", "bronze", "shining"), "item/armour_storm_dragon_armour"),
            (("black", "acid"), "item/armour_acid_dragon_armour"),
            (("green", "poison", "swamp"), "item/armour_swamp_dragon_armour"),
            (("gold", "power", "multi"), "item/armour_golden_dragon_armour"),
            (("law", "balance", "pearl", "pseudo"), "item/armour_pearl_dragon_armour"),
            (("shadow", "dark", "nether"), "item/armour_shadow_dragon_armour"),
            (("crystal", "silver", "quicksilver", "mithril"), "item/armour_quicksilver_dragon_armour"),
            (("steam", "water"), "item/armour_steam_dragon_armour"),
        ]
        for words, tile in dsm_map:
            if any(w in nl for w in words) and tile in index_map:
                return tile, "FFFFFF"
        return safe_key(["item/armour_golden_dragon_armour", "item/armour_fire_dragon_armour"]), ATTR_TINT.get(attr, "FFFFFF")

    if tval == 37:  # TV_HARD_ARMOR
        if "crystal" in nl or "mithril" in nl or "adamantite" in nl:
            return safe_key(["item/armour_crystal_plate", "item/armour_plate1"]), "FFFFFF"
        if "plate" in nl or "full" in nl:
            return safe_key(["item/armour_plate1", "item/armour_crystal_plate"]), "FFFFFF"
        if "scale" in nl or "brigandine" in nl or "lamellar" in nl:
            return safe_key(["item/armour_scale_mail1", "item/armour_chain_mail1"]), "FFFFFF"
        if "ring mail" in nl:
            return safe_key(["item/armour_ring_mail1", "item/armour_chain_mail1"]), "FFFFFF"
        return safe_key(["item/armour_chain_mail1", "item/armour_plate1"]), "FFFFFF"

    if tval == 36:  # TV_SOFT_ARMOR
        if "robe" in nl or "kimono" in nl or "rag" in nl:
            return safe_key(["item/armour_robe1", "item/armour_robe_art1"]), "FFFFFF"
        if "troll" in nl or "hide" in nl or "pelt" in nl:
            return safe_key(["item/armour_troll_leather_armour", "item/armour_animal_skin1"]), "FFFFFF"
        return safe_key(["item/armour_leather_armour1", "item/armour_robe1"]), "FFFFFF"

    if tval == 35:  # TV_CLOAK
        if "dragon wing" in nl:
            return prefer(index_map, "dragon_wings", safe_key(["item/armour_cloak2", "item/armour_cloak1_leather"])), (
                "FFFFFF" if prefer(index_map, "dragon_wings", "") else "4CC460"
            )
        if "shadow" in nl or "elven" in nl or "ethereal" in nl:
            return safe_key(["item/armour_cloak2", "item/armour_cloak1_leather"]), "FFFFFF"
        if "fur" in nl or "scarf" in nl:
            return safe_key(["item/armour_scarf1", "item/armour_cloak1_leather"]), "FFFFFF"
        return safe_key(["item/armour_cloak1_leather", "item/armour_cloak2"]), "FFFFFF"

    if tval == 34:  # TV_SHIELD
        if "mirror" in nl:
            return safe_key(["item/misc_phantom_mirror", "item/armour_kite_shield1"]), "FFFFFF"
        if "dragon" in nl:
            return safe_key(["item/armour_urand_storm_queen", "item/armour_tower_shield1"]), "FFFFFF"
        if "tower" in nl or "large" in nl or "knight" in nl:
            return safe_key(["item/armour_tower_shield1", "item/armour_kite_shield1"]), "FFFFFF"
        if "small" in nl or "buckler" in nl:
            return safe_key(["item/armour_buckler1", "item/armour_kite_shield1"]), "FFFFFF"
        return safe_key(["item/armour_kite_shield1", "item/armour_buckler1"]), "FFFFFF"

    if tval == 33:  # TV_CROWN
        return safe_key(["item/armour_urand_crown_of_vainglory", "item/armour_helmet_art1"]), "FFFFFF"

    if tval == 32:  # TV_HELM
        if "dragon" in nl:
            return safe_key(["item/armour_urand_dragonmask", "item/armour_helmet_art1"]), "FFFFFF"
        if "kabuto" in nl:
            return prefer(index_map, "kabuto", safe_key(["item/armour_helmet_art1", "item/armour_helmet1"])), "FFFFFF"
        if "jingasa" in nl:
            return safe_key(["item/armour_hat1", "item/armour_hat_explorer"]), "FFFFFF"
        if "cap" in nl or "hat" in nl or "hood" in nl:
            return safe_key(["item/armour_hat1", "item/armour_wizard_hat"]), "FFFFFF"
        return safe_key(["item/armour_helmet1", "item/armour_helmet_art1"]), "FFFFFF"

    if tval == 31:  # TV_GLOVES
        if "dragon" in nl:
            return safe_key(["item/armour_urand_war", "item/armour_glove1"]), "FFFFFF"
        if "caestus" in nl or "hand" in nl:
            return safe_key(["item/armour_urand_fencer", "item/armour_glove1"]), "FFFFFF"
        if "gauntlet" in nl:
            return safe_key(["item/armour_urand_power_gloves", "item/armour_glove1"]), "FFFFFF"
        return safe_key(["item/armour_glove1", "item/armour_urand_war"]), "FFFFFF"

    if tval == 30:  # TV_BOOTS
        if "dragon" in nl or "pair of metal" in nl or "greave" in nl:
            return safe_key(["item/armour_boots_art1", "item/armour_boots1"]), "FFFFFF"
        if "hard" in nl or "iron" in nl:
            return safe_key(["item/armour_boots_ego1", "item/armour_boots1"]), "FFFFFF"
        return safe_key(["item/armour_boots1", "item/armour_boots_ego1"]), "FFFFFF"

    # --- JEWELRY ---
    if tval == 45:  # TV_RING
        ring_pool = [k for k in item_keys_list if k.startswith("item/ring_")]
        fb = ring_pool[sval % len(ring_pool)] if ring_pool else "item/ring_gold"
        k, hit = best_match(toks, ["item/ring_"], item_tokens, fb)
        return k, ("FFFFFF" if hit else ATTR_TINT.get(attr, "FFFFFF"))

    if tval == 40:  # TV_AMULET
        am_pool = [k for k in item_keys_list if k.startswith("item/amulet_")]
        fb = am_pool[sval % len(am_pool)] if am_pool else "item/amulet_amethyst"
        k, hit = best_match(toks, ["item/amulet_"], item_tokens, fb)
        return k, ("FFFFFF" if hit else ATTR_TINT.get(attr, "FFFFFF"))

    # --- POTIONS (full 32x32 bottles only; never *_i_* corner overlay badges) ---
    if tval in (75, 76):
        pot_semantic = [
            (("mana", "magic"), "item/potion_brilliant_blue"),
            (("healing", "heal", "life"), "item/potion_ruby"),
            (("cure", "curing", "restore"), "item/potion_emerald"),
            (("speed", "haste"), "item/potion_golden"),
            (("berserk", "heroism", "boldness"), "item/potion_orange"),
            (("invis",), "item/potion_silver"),
            (("resist", "invuln"), "item/potion_cyan"),
            (("experience", "enlightenment", "self knowledge"), "item/potion_white"),
            (("strength", "brawn", "might", "giant"), "item/potion_magenta"),
            (("mutat", "polymorph", "new life"), "item/potion_fizzy"),
            (("poison", "death", "ruination"), "item/potion_dark"),
            (("blood",), "item/potion_purple_red"),
        ]
        for words, tile in pot_semantic:
            if any(w in nl for w in words) and tile in index_map:
                return tile, "FFFFFF"
        pool = [c for c in POTION_COLORS if c in index_map]
        return pool[sval % len(pool)], "FFFFFF"

    # --- SCROLLS (full 32x32 scrolls only; never *_i_* corner overlay badges) ---
    if tval == 70:
        scr_semantic = [
            (("acquirement",), "item/scroll_scroll_yellow"),
            (("identify",), "item/scroll_scroll_cyan"),
            (("teleport", "word of recall"), "item/scroll_scroll_blue"),
            (("phase door", "blink"), "item/scroll_scroll_cyan"),
            (("mapping", "detect"), "item/scroll_scroll_green"),
            (("enchant weapon", "brand", "artifact"), "item/scroll_scroll_red"),
            (("enchant armour", "enchant armor"), "item/scroll_scroll_blue"),
            (("remove curse",), "item/scroll_scroll"),
            (("curse",), "item/scroll_scroll_grey"),
            (("recharge", "recharging"), "item/scroll_scroll_yellow"),
            (("fear", "scare", "aggravate"), "item/scroll_scroll_purple"),
            (("holy", "blessing", "chant", "prayer", "warding"), "item/scroll_scroll_yellow"),
            (("summon", "genocide", "banish", "destruction", "torment"), "item/scroll_scroll_purple"),
            (("amnesia", "forget"), "item/scroll_scroll_grey"),
            (("fire", "immol", "flame"), "item/scroll_scroll_red"),
            (("fog", "darkness", "light"), "item/scroll_scroll_brown"),
        ]
        for words, tile in scr_semantic:
            if any(w in nl for w in words) and tile in index_map:
                return tile, "FFFFFF"
        pool = [c for c in SCROLL_COLORS if c in index_map]
        return pool[sval % len(pool)], "FFFFFF"

    # --- DEVICES (Wands, Staves, Rods -- full 32x32 sprites only) ---
    if tval == 55:
        st_pool = [k for k in item_keys_list if k.startswith("item/staff_") and "_i_" not in k]
        fb = st_pool[sval % len(st_pool)] if st_pool else "item/staff_staff00"
        return fb, ATTR_TINT.get(attr, "FFFFFF")
    if tval == 65:
        w_pool = [k for k in item_keys_list if k.startswith("item/wand_gem_")]
        fb = w_pool[sval % len(w_pool)] if w_pool else "item/wand_gem_gold"
        return fb, ATTR_TINT.get(attr, "FFFFFF")
    if tval == 66:
        return safe_key(["item/misc_lightning_rod", "item/wand_gem_silver"]), ATTR_TINT.get(attr, "FFFFFF")

    # --- MUSHROOMS & PROVISIONS ---
    if tval == 80:
        if sval < 25:
            mush = prefer(index_map, "mushroom", "mon/fungi_plants_burstshroom")
            return mush, ATTR_TINT.get(attr, "FFFFFF")
        if "jelly" in nl or "honey" in nl:
            return safe_key(["item/food_honeycomb", "item/food_bread_ration"]), "FFFFFF"
        if "meat" in nl or "jerky" in nl or "sausage" in nl:
            return safe_key(["item/food_meat_ration", "item/food_bread_ration"]), "FFFFFF"
        return safe_key(["item/food_bread_ration", "item/food_fruit"]), "FFFFFF"
    if tval == 77:  # PARCHMENT
        return safe_key(["item/scroll_scroll", "item/parchment_parchment"]), "FFFFFF"

    # --- SPELLBOOKS (Realm-color-coded!) ---
    if 90 <= tval <= 115:
        tile = SPELLBOOK_BY_TVAL.get(tval, "item/book_dark_blue")
        return (tile if tile in index_map else "item/book_dark_blue"), "FFFFFF"

    # --- GOLD, LIGHTS, CHESTS, MISC ---
    if tval in (100, 127):
        return safe_key(["item/gold_01", "item/gold_gold_pile"]), "FFFFFF"
    if tval == 39:  # TV_LITE
        if "orb" in nl or "star" in nl or "phial" in nl or "arkenstone" in nl or "palantir" in nl:
            return safe_key(["item/orb_of_zot1", "item/misc_lantern"]), "FFFFFF"
        return safe_key(["item/misc_lantern", "item/misc_lamp"]), "FFFFFF"
    if tval == 7:  # TV_CHEST
        return safe_key(["item/misc_box_of_beasts", "item/misc_chest"]), "FFFFFF"

    fb = safe_key(["item/misc_crystal", "item/misc_stone", "item/gold_01"])
    k, hit = best_match(toks, ["item/misc_", "item/gem_"], item_tokens, fb)
    return k, ("FFFFFF" if hit else ATTR_TINT.get(attr, "FFFFFF"))


def build_artifact_overrides(arts, index_map):
    """Generate verified A:<art_id>:<tile_key>:<tint_hex> overrides (Section 5C + Tier 2)."""
    ov = {
        # --- M4 Artifact Sets (398..410) ---
        398: ("item/armour_helmet_art1", "FFFFFF"),               # Golem Helm 'Aegis Core'
        399: ("item/armour_urand_forgewarden", "FFFFFF"),         # Golem Plate 'Iron Bastion'
        400: ("item/armour_urand_war", "FFFFFF"),                 # Golem Gauntlets 'Piston Fist'
        401: ("item/armour_boots1", "B8C0C8"),                    # Golem Greaves 'Treadplate'
        402: ("item/weapon_spwpn_wucad_mu", "FFFFFF"),            # Wizardstaff 'Astral Conduit'
        403: ("item/armour_urand_night", "FFFFFF"),               # Robe 'Starweave Mantle'
        404: ("item/armour_urand_crown_of_vainglory", "FFFFFF"),  # Circlet 'Mind's Eye'
        405: ("item/weapon_urand_force_lance", "FFFFFF"),         # Spear 'Skybreaker'
        406: ("item/armour_urand_storm_queen", "FFFFFF"),         # Shield 'Stormwall'
        407: ("item/armour_urand_clouds", "FFFFFF"),              # Cloak 'Galewing'
        408: ("item/weapon_urand_throatcutter", "FFFFFF"),        # Dagger 'Nightfang'
        409: ("item/armour_urand_thief", "FFFFFF"),               # Soft Leather 'Umbral Shroud'
        410: ("item/armour_urand_assassin", "FFFFFF"),            # Boots 'Silent Step'
        # --- Signature Classic Fixed Artifacts ---
        10:  ("item/ring_fire", "FFFFFF"),                        # Narya
        11:  ("item/ring_ice", "FFFFFF"),                         # Nenya
        12:  ("item/ring_gold_blue", "FFFFFF"),                   # Vilya
        13:  (prefer(index_map, "sentient_ring", "item/ring_gold"), "FFFFFF"),  # The One Ring
        15:  ("item/armour_orb_randart1", "FFFFFF"),              # Palantir
        16:  ("item/weapon_hand_cannon", "E84A4A"),               # Gun 'Crimson'
        54:  ("item/armour_urand_power_gloves", "FFFFFF"),        # Gauntlets 'Paurhach'
        55:  ("item/armour_urand_war", "FFFFFF"),                 # Gauntlets of Corwin
        56:  ("item/armour_urand_power_gloves", "7CE0FF"),        # Gauntlets 'Pauraegen'
        57:  ("item/armour_urand_power_gloves", "7CF088"),        # Gauntlets 'Paurnen'
        58:  ("item/armour_urand_war", "C874F0"),                 # Gauntlets of Thanos
        59:  ("item/armour_urand_fencer", "FFFFFF"),              # Caestus of Fingolfin
        71:  ("item/weapon_spwpn_sword_of_cerebov", "FFFFFF"),    # Calris
        73:  ("item/weapon_spwpn_singing_sword", "FFFFFF"),       # Glamdring
        82:  ("item/weapon_urand_frostbite", "FFFFFF"),           # Ringil
        83:  ("item/weapon_urand_flaming_death", "FFFFFF"),       # Anduril
        88:  ("item/weapon_quickblade1", "FFFFFF"),               # Sting
        92:  ("item/weapon_urand_rift", "FFFFFF"),                # Vorpal Blade
        111: ("item/weapon_urand_dark_maul", "FFFFFF"),           # Grond
        117: ("item/weapon_hammer1", "FFE052"),                   # Hammer of Aule
        136: ("item/weapon_hammer1", "7CE0FF"),                   # Mjollnir
        151: (prefer(index_map, "mirror_crystal", "item/misc_phantom_mirror"), "FFFFFF"),  # Yata-no-Kagami
        153: ("item/weapon_dart_d", "FFFFFF"),                    # Black Arrow of Bard
        182: ("item/weapon_longbow1", "FFFFFF"),                  # Yumi of irresponsibility
        185: ("item/armour_urand_power_gloves", "FFE052"),        # Gauntlets
        190: ("item/weapon_spwpn_sword_of_zonguldrok", "FFFFFF"), # Stormbringer
        224: ("item/weapon_dart_c", "FFFFFF"),                    # Bolt of Wilhelm Tell
        245: (prefer(index_map, "harp", "item/misc_tambourine"), "FFFFFF"),
        246: (prefer(index_map, "harp", "item/misc_tambourine"), "FFFFFF"),
        262: (prefer(index_map, "harp", "item/misc_tambourine"), "FFFFFF"),
        268: (prefer(index_map, "hand_of_vecna", "item/armour_urand_crab_claws"), "FFFFFF"),
        270: ("item/weapon_dart_a", "FF7676"),                    # Cupid's Arrow
        273: ("item/weapon_hand_cannon", "7CE0FF"),               # Gun 'Railgun'
        292: ("item/weapon_sling_bullet1", "FFFFFF"),             # Iron Shot of David
        320: ("item/armour_urand_war", "7CE0FF"),                 # Jarngreipr
        329: ("item/orb_of_zot1", "FFFFFF"),                      # Arkenstone of Thrain
        379: ("item/armour_urand_fencer", "FFFFFF"),
        385: (prefer(index_map, "flute", "item/misc_horn"), "FFFFFF"),  # Flute of Krishna
        391: ("item/weapon_dart_a", "FFE052"),                    # Brahmastra
        396: (prefer(index_map, "space_suit", "item/armour_urand_maxwell"), "FFFFFF"),  # Space Suit of Vayu
        397: ("item/armour_urand_thief", "FFFFFF"),               # Unlight Cloak of Ungoliant
    }
    valid_a_ids = {a["id"] for a in arts if a["id"] > 0}
    return {aid: val for aid, val in ov.items() if aid in valid_a_ids and val[0] in index_map}


def build_explicit_monsters(index_map):
    return {
        # M4 Tactical Monsters (preserve!)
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
        # Tier 2 / Tier 1 Iconic Bosses & Uniques
        "morgoth, lord of darkness": (prefer(index_map, "morgoth", "mon/unique_dispater"), "FFFFFF"),
        "the serpent of chaos": ("mon/player_jormungandr", "FFFFFF"),
        "the unicorn of order": (prefer(index_map, "unicorn_of_order", "mon/holy_angel"), "FFFFFF"),
        "a plain gold ring": (prefer(index_map, "sentient_ring", "item/ring_gold"), "FFFFFF"),
        "sauron, the sorcerer": ("mon/unique_asmodeus", "FFFFFF"),
        "oberon, king of amber": ("mon/humanoids_demigod", "FFFFFF"),
        "great cthulhu": ("mon/abyss_tentacled_starspawn", "FFFFFF"),
        "star-spawn of cthulhu": ("mon/abyss_tentacled_starspawn", "FFFFFF"),
        "cerberus, guardian of hades": (prefer(index_map, "cerberus", "mon/animals_hell_hound"), "FFFFFF"),
        "yog-sothoth, the all-in-one": ("mon/abyss_wretched_star", "FFFFFF"),
        "shuma-gorath": (prefer(index_map, "beholder", "mon/eyes_shining_eye"), "FFFFFF"),
        "cyaegha": (prefer(index_map, "beholder", "mon/eyes_great_orb_of_eyes"), "FFFFFF"),
        "ahtu, avatar of nyarlathotep": ("mon/aberrations_tentacled_monstrosity", "FFE052"),
        "saruman of many colours": ("mon/vault_master_elementalist", "FFFFFF"),
        "the mouth of sauron": ("mon/humanoids_occultist", "FFFFFF"),
        "wolf, farmer maggot's dog": ("mon/animals_wolf", "FFFFFF"),
        "farmer maggot": ("mon/humanoids_halfling", "FFFFFF"),
        "smeagol": ("mon/humanoids_boggart", "FFFFFF"),
        "thorondor, lord of eagles": ("mon/animals_hippogriff", "FFFFFF"),
        "oremorj the cyberdemon": (prefer(index_map, "cyberdemon", "mon/demons_balrug"), "FFFFFF"),
        "godzilla": (prefer(index_map, "godzilla", "mon/dragons_shadow_dragon"), "FFFFFF"),
        # Severed-head / mannequin victims -> Tier 2 custom
        "wild cat": (prefer(index_map, "dungeon_cat", "mon/animals_raiju"), "FFFFFF"),
        "scruffy little dog": ("mon/animals_jackal", "FFFFFF"),
        "basement cat": (prefer(index_map, "dungeon_cat", "mon/animals_raiju"), "707070"),
        "sparrow": (prefer(index_map, "sparrow", "mon/animals_raven"), "FFFFFF"),
        "wild horse": (prefer(index_map, "horse", "mon/animals_yak"), "FFFFFF"),
        "war horse": (prefer(index_map, "horse", "mon/animals_yak"), "B8C0C8"),
        "sleipnir": (prefer(index_map, "horse", "mon/animals_yak"), "DCE4EC"),
        "giant octopus": ("mon/aquatic_octopode", "FFFFFF"),
        "giant squid": ("mon/aquatic_kraken_head", "FFFFFF"),
        "giant piranha": ("mon/aquatic_rock_fish", "FFFFFF"),
    }


def map_monster(mon, mon_tokens, mon_keys_list, index_map, explicit_mons):
    if mon["id"] == 0:
        return "mon/humanoids_human", "FFFFFF"
    name = mon["name"]
    nl = name.lower()
    ch = mon["d_char"]
    attr = mon["d_attr"]

    # 1. Exact explicit override
    if nl in explicit_mons and explicit_mons[nl][0] in index_map:
        return explicit_mons[nl]

    # 2. Iconic family/species direct matches (Tier 1 + Tier 2)
    if "beholder" in nl:
        return prefer(index_map, "beholder", "mon/eyes_great_orb_of_eyes"), (
            "FFFFFF" if prefer(index_map, "beholder", "") else ATTR_TINT.get(attr, "FFFFFF")
        )
    if "quylthulg" in nl:
        return prefer(index_map, "quylthulg", "mon/aberrations_tentacled_monstrosity"), ATTR_TINT.get(attr, "FFFFFF")
    if "xorn" in nl or "xaren" in nl:
        return prefer(index_map, "xorn", "mon/nonliving_nargun"), "FFFFFF"
    if "mimic" in nl and "chest" in nl:
        return prefer(index_map, "chest_mimic", "mon/amorphous_shapeshifter"), "FFFFFF"
    if "filthy rag" in nl:
        return prefer(index_map, "filthy_rag", "item/armour_urand_ratskin_cloak"), "FFFFFF"
    if "cyberdemon" in nl:
        return prefer(index_map, "cyberdemon", "mon/demons_balrug"), "FFFFFF"
    if "horse" in nl or "steed" in nl or "mare" in nl:
        return prefer(index_map, "horse", "mon/animals_yak"), ATTR_TINT.get(attr, "FFFFFF")
    if "cat" in tokenize(name) or "kitty" in nl or "feline" in nl or "kitten" in nl:
        return prefer(index_map, "dungeon_cat", "mon/animals_raiju"), ATTR_TINT.get(attr, "FFFFFF")
    if "sparrow" in nl or "finch" in nl or "robin" in nl or "canary" in nl:
        return prefer(index_map, "sparrow", "mon/animals_raven"), "FFFFFF"

    # 3. Pantheon Deities (replacing bald red humanoids_fire_giant!)
    if any(w in nl for w in ("zeus", "thor", "indra")):
        return "mon/humanoids_titan", "FFFFFF"
    if any(w in nl for w in ("hades", "yama", "hel,")):
        return "mon/unique_ereshkigal", "FFFFFF"
    if any(w in nl for w in ("odin", "freyr", "apollo", "poseidon", "ares", "hermes", "hephaestus")):
        return "mon/humanoids_demigod", "FFFFFF"
    if "loki" in nl:
        return "mon/unique_mara", "FFFFFF"
    if any(w in nl for w in ("athena", "freyja", "valkyrie", "artemis")):
        return "mon/holy_seraph", "FFFFFF"
    if any(w in nl for w in ("aphrodite", "hera", "frigg", "demeter", "kali", "parvati", "lakshmi", "saraswati", "hathor", "isis")):
        return "mon/unique_enchantress", "FFFFFF"
    if any(w in nl for w in ("brahma", "vishnu", "shiva")):
        return "mon/holy_ophan", "FFFFFF"

    # 4. Mimics & animated items by d_char
    mimic_by_char = {
        "$": "item/gold_01",
        "|": "mon/nonliving_spectral_lbl",
        "/": "mon/nonliving_spectral_axe",
        "\\": "mon/nonliving_spectral_mace",
        "?": "mon/nonliving_crystal_tome",
        "[": "mon/vault_antique_champion",
        "(": prefer(index_map, "filthy_rag", "item/armour_urand_ratskin_cloak"),
        "=": prefer(index_map, "sentient_ring", "item/ring_gold"),
        "~": "mon/nonliving_water_elemental",
        "{": "mon/nonliving_monarch_bomb",
        "%": "mon/nonliving_boulder1",
        "!": "item/potion_brilliant_blue",
        '"': "item/amulet_golden",
        "]": "item/armour_boots1",
        "&": prefer(index_map, "chest_mimic", "mon/amorphous_shapeshifter"),
    }
    if ch in mimic_by_char and mimic_by_char[ch] in index_map:
        return mimic_by_char[ch], "FFFFFF"

    # 5. Strict color-matched Dragons ('d'/'D')
    if ch in ("d", "D"):
        if "bone" in nl or "dracolich" in nl or "skeletal" in nl or "undead" in nl:
            return "mon/undead_bone_dragon", "FFFFFF"
        if "law" in nl or "balance" in nl or "pearl" in nl or "celestial" in nl:
            return "mon/holy_pearl_dragon", "FFFFFF"
        if "blue" in nl or "storm" in nl or "lightning" in nl or "sky" in nl:
            return "mon/dragons_storm_dragon", "FFFFFF"
        if "white" in nl or "ice" in nl or "frost" in nl or "cold" in nl:
            return "mon/dragons_ice_dragon", "FFFFFF"
        if "red" in nl or "fire" in nl or "hell" in nl or "flame" in nl:
            return "mon/dragons_fire_dragon", "FFFFFF"
        if "gold" in nl or "power" in nl or "multi" in nl or "chaos" in nl:
            return "mon/dragons_golden_dragon", "FFFFFF"
        if "black" in nl or "shadow" in nl or "dark" in nl or "night" in nl or "death" in nl:
            return "mon/dragons_shadow_dragon", "FFFFFF"
        if "green" in nl or "acid" in nl or "poison" in nl or "venom" in nl:
            return "mon/dragons_acid_dragon", "FFFFFF"
        if "bronze" in nl or "silver" in nl or "crystal" in nl or "ethereal" in nl or "time" in nl:
            return "mon/dragons_quicksilver_dragon", "FFFFFF"
        return ("mon/dragons_wyvern" if ch == "d" else "mon/dragons_golden_dragon"), ATTR_TINT.get(attr, "FFFFFF")

    # 6. Hybrids ('H') & Humanoids ('h')
    if ch == "H":
        if "hydra" in nl:
            return "mon/dragons_hydra1", "FFFFFF"
        if "griffon" in nl or "griffin" in nl or "hippogriff" in nl:
            return "mon/animals_hippogriff", "FFFFFF"
        if "owlbear" in nl:
            return "mon/animals_black_bear", "FFFFFF"
        if "gorgon" in nl or "medusa" in nl:
            return "mon/demihumanoids_naga_mage", "FFFFFF"
        if "minotaur" in nl or "maulotaur" in nl:
            return "mon/demihumanoids_minotaur", "FFFFFF"
        if "behemoth" in nl:
            return "mon/animals_elephant_dire", "FFFFFF"
        if "jabberwock" in nl:
            return "mon/dragons_lindwurm", "FFFFFF"
        if "cockatrice" in nl:
            return "mon/animals_caustic_shrike", "FFFFFF"
        if "anubis" in nl:
            return "mon/humanoids_gnoll_shaman", "FFFFFF"
        if "ammit" in nl:
            return "mon/animals_crocodile", "FFFFFF"
        if "seth" in nl:
            return "mon/demons_executioner", "FFFFFF"
        return "mon/animals_manticore", ATTR_TINT.get(attr, "FFFFFF")

    if ch == "h":
        if "hobbit" in nl or "halfling" in nl:
            return "mon/humanoids_halfling", "FFFFFF"
        if "dwarf" in nl or "nibelung" in nl or "gnome" in nl:
            return "mon/humanoids_dwarf", "FFFFFF"
        if "elf" in nl or "elven" in nl:
            return "mon/humanoids_elf", "FFFFFF"

    if ch == "e":
        if "devast" in nl or "death" in nl or "evil" in nl:
            return "mon/eyes_eye_of_devastation", "FFFFFF"
        if "gold" in nl:
            return "mon/eyes_golden_eye", "FFFFFF"
        if "glass" in nl or "crystal" in nl:
            return "mon/eyes_glass_eye", "FFFFFF"
        if "shining" in nl or "bright" in nl or "disench" in nl:
            return "mon/eyes_shining_eye", "FFFFFF"
        return "mon/eyes_great_orb_of_eyes", ATTR_TINT.get(attr, "FFFFFF")

    def pick_mon(substrs):
        for s in substrs:
            for k in mon_keys_list:
                if s in k and not any(k.startswith(ep) for ep in EXCLUDED_MON_PREFIXES):
                    return k
        return "mon/humanoids_human"

    char_map = {
        "u": (["mon/demons_", "mon/panlord_"], pick_mon(["mon/demons_crimson_imp", "mon/demons_"])),
        "U": (["mon/demons_", "mon/panlord_", "mon/unique_"], pick_mon(["mon/demons_balrug", "mon/demons_executioner"])),
        "z": (["mon/undead_"], pick_mon(["mon/undead_zombie", "mon/undead_ghoul"])),
        "s": (["mon/undead_"], pick_mon(["mon/undead_skeleton"])),
        "L": (["mon/undead_", "mon/unique_"], pick_mon(["mon/undead_lich", "mon/undead_ancient_lich"])),
        "V": (["mon/undead_", "mon/unique_"], pick_mon(["mon/undead_vampire"])),
        "W": (["mon/undead_"], pick_mon(["mon/undead_wraith", "mon/undead_shadow"])),
        "G": (["mon/undead_"], pick_mon(["mon/undead_phantom", "mon/undead_flayed_ghost"])),
        "M": (["mon/undead_"], pick_mon(["mon/undead_mummy"])),
        "o": (["mon/humanoids_"], pick_mon(["mon/humanoids_orc"])),
        "T": (["mon/humanoids_", "mon/demihumanoids_"], pick_mon(["mon/humanoids_troll"])),
        "O": (["mon/humanoids_", "mon/demihumanoids_"], pick_mon(["mon/humanoids_ogre"])),
        "P": (["mon/humanoids_", "mon/demihumanoids_", "mon/unique_"], pick_mon(["mon/humanoids_stone_giant", "mon/humanoids_titan"])),
        "k": (["mon/humanoids_"], pick_mon(["mon/humanoids_kobold"])),
        "h": (["mon/humanoids_", "mon/demihumanoids_"], pick_mon(["mon/humanoids_elf", "mon/humanoids_dwarf"])),
        "p": (["mon/humanoids_", "mon/unique_"], pick_mon(["mon/humanoids_human", "mon/humanoids_necromancer"])),
        "t": (["mon/humanoids_"], pick_mon(["mon/humanoids_human"])),
        "S": (["mon/animals_"], pick_mon(["mon/animals_tarantella", "mon/animals_wolf_spider"])),
        "j": (["mon/amorphous_", "mon/fungi_plants_"], pick_mon(["mon/amorphous_jelly", "mon/amorphous_acid_blob"])),
        "i": (["mon/amorphous_", "mon/fungi_plants_"], pick_mon(["mon/amorphous_acid_blob", "mon/amorphous_jelly"])),
        "g": (["mon/nonliving_", "mon/statues_"], pick_mon(["mon/nonliving_iron_golem", "mon/nonliving_crystal_guardian"])),
        "E": (["mon/nonliving_", "mon/demons_"], pick_mon(["mon/nonliving_fire_elemental", "mon/nonliving_air_elemental"])),
        "v": (["mon/nonliving_"], pick_mon(["mon/nonliving_spatial_vortex1", "mon/nonliving_twister"])),
        "A": (["mon/holy_", "mon/unique_"], pick_mon(["mon/holy_angel", "mon/holy_daeva"])),
        "C": (["mon/animals_"], pick_mon(["mon/animals_wolf", "mon/animals_hound", "mon/animals_jackal"])),
        "Z": (["mon/animals_"], pick_mon(["mon/animals_hell_hound", "mon/animals_hound"])),
        "f": (["mon/animals_"], pick_mon(["mon/animals_raiju", "mon/animals_manticore", "mon/animals_warg"])),
        "B": (["mon/animals_"], pick_mon(["mon/animals_raven", "mon/animals_caustic_shrike", "mon/animals_hippogriff"])),
        "b": (["mon/animals_"], pick_mon(["mon/animals_bat", "mon/animals_vampire_bat"])),
        "J": (["mon/animals_"], pick_mon(["mon/animals_anaconda", "mon/animals_adder", "mon/animals_black_mamba"])),
        "R": (["mon/animals_"], pick_mon(["mon/animals_komodo_dragon", "mon/animals_basilisk", "mon/animals_crocodile"])),
        "r": (["mon/animals_"], pick_mon(["mon/animals_rat", "mon/animals_green_rat"])),
        "q": (["mon/animals_"], pick_mon(["mon/animals_yak", "mon/animals_elephant", "mon/animals_hog"])),
        "a": (["mon/animals_"], pick_mon(["mon/animals_clockroach", "mon/animals_radroach", "mon/animals_goliath_beetle"])),
        "c": (["mon/animals_"], pick_mon(["mon/animals_assassin_centipede", "mon/animals_goliath_beetle"])),
        "I": (["mon/animals_"], pick_mon(["mon/animals_hornet", "mon/animals_killer_bee"])),
        "K": (["mon/animals_"], pick_mon(["mon/animals_boulder_beetle", "mon/animals_goliath_beetle"])),
        "l": (["mon/aquatic_", "mon/animals_"], pick_mon(["mon/aquatic_rock_fish", "mon/animals_tyrant_leech"])),
        "w": (["mon/animals_"], pick_mon(["mon/animals_ribbon_worm", "mon/animals_brain_worm"])),
        "m": (["mon/fungi_plants_"], pick_mon(["mon/fungi_plants_wandering_mushroom", "mon/fungi_plants_burstshroom"])),
        ",": (["mon/fungi_plants_"], pick_mon(["mon/fungi_plants_burstshroom", "mon/fungi_plants_deathcap"])),
        "#": (["mon/fungi_plants_", "mon/nonliving_"], pick_mon(["mon/fungi_plants_plant_01", "mon/fungi_plants_bush2"])),
        "n": (["mon/humanoids_", "mon/demihumanoids_"], pick_mon(["mon/demihumanoids_naga_mage", "mon/humanoids_naga"])),
        "y": (["mon/humanoids_", "mon/animals_"], pick_mon(["mon/humanoids_boggart", "mon/humanoids_goblin"])),
        "Y": (["mon/animals_", "mon/humanoids_"], pick_mon(["mon/animals_polar_bear", "mon/humanoids_troll"])),
        "X": (["mon/nonliving_", "mon/aberrations_"], pick_mon(["mon/nonliving_nargun", "mon/nonliving_gargoyle"])),
        "Q": (["mon/aberrations_", "mon/fungi_plants_"], pick_mon(["mon/aberrations_tentacled_monstrosity"])),
        "F": (["mon/animals_"], pick_mon(["mon/animals_bullfrog", "mon/animals_goliath_frog"])),
    }

    toks = tokenize(name)
    prefs, fb = char_map.get(ch, ([], "mon/humanoids_human"))
    k, hit = best_match(toks, prefs, mon_tokens, fb)
    if not hit and ch not in ("Q", "e", "v", "j", "i", "m", ",", "a", "S"):
        k2, hit2 = best_match(toks, [], mon_tokens, fb)
        if hit2:
            k, hit = k2, True

    color_words = {"red", "blue", "green", "white", "black", "gold", "silver", "bronze", "purple", "yellow", "orange", "shadow", "crystal", "ice", "fire", "acid", "poison", "chaos"}
    tint = "FFFFFF"
    if not hit or (ch in ("Z", "j", "i", "v", "m", "e") and not (set(toks) & set(tokenize(k)) & color_words)):
        tint = ATTR_TINT.get(attr, "FFFFFF")
    return k, tint


def map_player_race(rid, rname, index_map):
    """Tier 1 + Tier 2 verified Race & Monster Race mapping (Section 5A + 6) -- ZERO broken human/shadow fallbacks!"""
    explicit = {
        "RACE_HUMAN": "player/race_human",
        "RACE_TONBERRY": prefer(index_map, "tonberry", "player/race_frog"),
        "RACE_DEMIGOD": "player/race_demigod",
        "RACE_HOBBIT": "player/race_hobbit",
        "RACE_GNOME": "player/race_gnome",
        "RACE_DWARF": "player/race_dwarf",
        "RACE_SNOTLING": "mon/humanoids_goblin",
        "RACE_HALF_TROLL": "player/race_troll",
        "RACE_AMBERITE": "mon/humanoids_demigod",
        "RACE_HIGH_ELF": "player/race_elf",
        "RACE_BARBARIAN": "player/race_human",
        "RACE_OGRE": "player/race_ogre",
        "RACE_HALF_GIANT": "mon/humanoids_stone_giant",
        "RACE_HALF_TITAN": "mon/humanoids_titan",
        "RACE_CYCLOPS": "mon/humanoids_cyclops",
        "RACE_YEEK": "mon/humanoids_boggart",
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
        "RACE_ENT": "mon/fungi_plants_treant",
        "RACE_ARCHON": "mon/holy_seraph",
        "RACE_BALROG": "mon/demons_balrug",
        "RACE_DUNADAN": "player/race_human",
        "RACE_SHADOW_FAIRY": "mon/nonliving_shadow_spriggan",
        "RACE_KUTAR": prefer(index_map, "kutar", "player/race_gnoll"),
        "RACE_ANDROID": prefer(index_map, "android", "player/race_coglin"),
        "RACE_DOPPELGANGER": "mon/amorphous_glowing_shapeshifter",
        "RACE_WOOD_ELF": "player/race_elf",
        "RACE_HALF_ORC": "player/race_orc",
        "RACE_EINHERI": "player/race_meteoran",
        "RACE_WEREWOLF": "player/race_gnoll",
        "RACE_BOIT": "player/race_tengu",
        "RACE_BEORNING": "mon/animals_black_bear",
        "RACE_TOMTE": "player/race_gnome",
        "RACE_IGOR": "player/race_ghoul",
        "RACE_CENTAUR": "player/race_centaur",
        # All 27 Monster Races -- ZERO player/race_human fallbacks!
        "RACE_MON_JELLY": "mon/amorphous_jelly",
        "RACE_MON_SPIDER": "mon/animals_tarantella",
        "RACE_MON_DRAGON": "mon/dragons_fire_dragon",
        "RACE_MON_LICH": "mon/undead_lich",
        "RACE_MON_XORN": prefer(index_map, "xorn", "mon/nonliving_nargun"),
        "RACE_MON_ANGEL": "mon/holy_angel",
        "RACE_MON_HOUND": "mon/animals_hound",
        "RACE_MON_GIANT": "mon/humanoids_stone_giant",
        "RACE_MON_BEHOLDER": prefer(index_map, "beholder", "mon/eyes_great_orb_of_eyes"),
        "RACE_MON_DEMON": "mon/demons_balrug",
        "RACE_MON_HYDRA": "mon/dragons_hydra1",
        "RACE_MON_LEPRECHAUN": "player/race_spriggan",
        "RACE_MON_TROLL": "player/race_troll",
        "RACE_MON_ELEMENTAL": "mon/nonliving_fire_elemental",
        "RACE_MON_SWORD": "mon/nonliving_spectral_lbl",
        "RACE_MON_GOLEM": "mon/nonliving_iron_golem",
        "RACE_MON_QUYLTHULG": prefer(index_map, "quylthulg", "mon/aberrations_tentacled_monstrosity"),
        "RACE_MON_POSSESSOR": "player/race_spectre",
        "RACE_MON_VAMPIRE": "player/race_vampire",
        "RACE_MON_RING": prefer(index_map, "sentient_ring", "item/ring_gold"),
        "RACE_MON_MIMIC": prefer(index_map, "chest_mimic", "mon/amorphous_shapeshifter"),
        "RACE_MON_CENTIPEDE": "mon/animals_assassin_centipede",
        "RACE_MON_VORTEX": "mon/nonliving_spatial_vortex1",
        "RACE_MON_ARMOR": prefer(index_map, "filthy_rag", "item/armour_urand_ratskin_cloak"),
        "RACE_MON_ORC": "player/race_orc",
        "RACE_MON_PUMPKIN": "mon/player_jack_o_lantern",
        "RACE_MON_MUMMY": "player/race_mummy",
    }
    key = explicit.get(rname, "player/race_human")
    assert key in index_map, f"Missing race key {key} for {rname}"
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


def generate_prf_and_update_manifest(repo_root, index_map, out_dir, prf_path, custom_meta=None):
    edit_dir = os.path.join(repo_root, "lib", "edit")
    feats = parse_edit_file(os.path.join(edit_dir, "f_info.txt"), "f")
    objs = [x for x in parse_edit_file(os.path.join(edit_dir, "k_info.txt"), "k") if x["tval"] is not None]
    arts = parse_edit_file(os.path.join(edit_dir, "a_info.txt"), "a")
    mons = parse_edit_file(os.path.join(edit_dir, "r_info.txt"), "r")
    duns = parse_edit_file(os.path.join(edit_dir, "d_info.txt"), "d")
    races = parse_races(os.path.join(repo_root, "src", "defines.h"))

    mon_keys = [k for k in index_map if k.startswith("mon/")]
    item_keys = [k for k in index_map if k.startswith("item/") and "_i_" not in k]
    mon_tokens = build_token_index(mon_keys, exclude_prefixes=EXCLUDED_MON_PREFIXES)
    item_tokens = build_token_index(item_keys)
    explicit_mons = build_explicit_monsters(index_map)
    art_overrides = build_artifact_overrides(arts, index_map)

    prf_lines = [
        "# CrawlBand 100% DCSS 0.35.0 CC0 + Custom 32x32 Tile Mapping",
        "# Generated by scripts/ingest_dcss_tiles.py (pure ASCII)",
        "# Formats:",
        "#   F:<feat_id>:<tile_key>:<tint_hex>",
        "#   K:<tval>:<sval>:<tile_key>:<tint_hex>",
        "#   A:<art_id>:<tile_key>:<tint_hex>",
        "#   R:<r_idx>:<tile_key>:<tint_hex>",
        "#   P:<race_id>:<tile_key>:<tint_hex>",
        "#   B:<dun_id>:<floor_key>:<wall_key>:<floor_tint>:<wall_tint>",
        "",
        "# --- Terrain Features (f_info.txt) ---",
    ]
    for feat in feats:
        key, tint = map_feature(feat, index_map)
        assert key in index_map and "_i_" not in key, f"Invalid or overlay feat key {key}"
        prf_lines.append(f"F:{feat['id']}:{key}:{tint}")

    prf_lines.append("")
    prf_lines.append("# --- Base Objects (k_info.txt) ---")
    for obj in objs:
        key, tint = map_object(obj, item_tokens, item_keys, index_map)
        assert key in index_map and "_i_" not in key, f"Invalid or overlay item key {key}"
        prf_lines.append(f"K:{obj['tval']}:{obj['sval']}:{key}:{tint}")

    prf_lines.append("")
    prf_lines.append("# --- Fixed Artifact Overrides (a_info.txt, incl. M4 Sets 398..410) ---")
    for aid in sorted(art_overrides):
        key, tint = art_overrides[aid]
        assert key in index_map and "_i_" not in key, f"Invalid or overlay artifact key {key}"
        prf_lines.append(f"A:{aid}:{key}:{tint}")

    prf_lines.append("")
    prf_lines.append("# --- Monsters (r_info.txt) ---")
    for mon in mons:
        key, tint = map_monster(mon, mon_tokens, mon_keys, index_map, explicit_mons)
        assert key in index_map and "_i_" not in key, f"Invalid or overlay monster key {key}"
        prf_lines.append(f"R:{mon['id']}:{key}:{tint}")

    prf_lines.append("")
    prf_lines.append("# --- Player Races (defines.h MAX_RACES=74) ---")
    for rid, rname in races:
        key, tint = map_player_race(rid, rname, index_map)
        assert key in index_map and "_i_" not in key, f"Invalid or overlay race key {key}"
        prf_lines.append(f"P:{rid}:{key}:{tint}")

    prf_lines.append("")
    prf_lines.append("# --- Dungeon Branch Themes (d_info.txt) ---")
    for dun in duns:
        fk, wk, ft, wt = map_dungeon_branch(dun)
        assert fk in index_map and wk in index_map and "_i_" not in fk and "_i_" not in wk, f"Invalid branch keys {fk}, {wk}"
        prf_lines.append(f"B:{dun['id']}:{fk}:{wk}:{ft}:{wt}")

    os.makedirs(os.path.dirname(prf_path), exist_ok=True)
    with open(prf_path, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(prf_lines) + "\n")

    manifest_path = os.path.join(out_dir, "manifest.json")
    if os.path.isfile(manifest_path):
        with open(manifest_path, "r", encoding="ascii") as mf:
            manifest = json.load(mf)
        if custom_meta is not None:
            manifest["atlases"] = [a for a in manifest["atlases"] if a["atlas_id"] != 5]
            manifest["atlases"].append(custom_meta)
            manifest["total_atlas_bytes"] = sum(a["bytes"] for a in manifest["atlases"])
            manifest["audit"]["packed_unique_tiles"] = len(index_map)
            manifest["audit"]["custom_cc0_tiles"] = custom_meta["tile_count"]
        manifest["generated_utc"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        manifest["coverage"] = {
            "features": len(feats),
            "objects": len(objs),
            "artifact_overrides": len(art_overrides),
            "monsters": len(mons) - 1,
            "monster_records_including_zero": len(mons),
            "races": len(races),
            "dungeons": len(duns) - 1,
            "branch_records_including_wilderness": len(duns),
        }
        with open(manifest_path, "w", encoding="ascii", newline="\n") as mf:
            json.dump(manifest, mf, indent=2)
            mf.write("\n")

    print(
        f"[prf] Wrote {prf_path}: F={len(feats)}, K={len(objs)}, A={len(art_overrides)}, "
        f"R={len(mons)}, P={len(races)}, B={len(duns)} (indexed={len(index_map)})"
    )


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
    ap = argparse.ArgumentParser(description="Ingest DCSS 0.35.0 CC0 + Custom 32x32 tiles and build CrawlBand atlases + PRF.")
    ap.add_argument("--crawl-dir", help="Existing local clone of crawl/crawl@0.35.0")
    ap.add_argument("--tiles-dir", help="Existing local clone of crawl/tiles")
    ap.add_argument("--repo-root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--keep-tmp", action="store_true")
    ap.add_argument("--remap-only", action="store_true", help="Regenerate tiles-dcss32.prf from existing tiles_index.txt")
    ap.add_argument("--repack-custom-and-remap", action="store_true", help="Preserve Atlases 0..4, pack Atlas 5 (atlas_custom.png) from custom/*.png, and rebuild index + PRF")
    args = ap.parse_args()

    repo_root = os.path.abspath(args.repo_root)
    out_dir = os.path.join(repo_root, "lib", "xtra", "dcss32")
    custom_dir = os.path.join(out_dir, "custom")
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
        generate_prf_and_update_manifest(repo_root, index_map, out_dir, prf_path)
        return

    magick_bin = find_magick()

    if args.repack_custom_and_remap:
        # Preserve Atlas 0..4 entries from tiles_index.txt
        base_lines = [
            "# CrawlBand DCSS 0.35.0 CC0 + Custom 32x32 Tile Atlas Index",
            "# Format: <key> <atlas_id> <col> <row>",
            "# Atlases: 0=atlas_dngn.png 1=atlas_mon.png 2=atlas_item.png 3=atlas_player.png 4=atlas_misc.png 5=atlas_custom.png",
            "",
        ]
        index_map = {}
        with open(index_path, "r", encoding="ascii") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                key, aid_s, col_s, row_s = s.split()
                aid, col, row = int(aid_s), int(col_s), int(row_s)
                if aid == 5:
                    continue
                index_map[key] = (aid, col, row)
                base_lines.append(f"{key} {aid} {col} {row}")

        custom_entries = curate_custom_atlas(custom_dir)
        if not custom_entries:
            raise RuntimeError(f"No custom PNGs found in {custom_dir}")
        out_png = os.path.join(out_dir, "atlas_custom.png")
        w, h, cols, rows, placed = build_atlas(magick_bin, out_png, custom_entries)
        vw, vh = verify_png_header(out_png)
        assert (vw, vh) == (w, h)
        fsize = os.path.getsize(out_png)
        print(f"[atlas 5] atlas_custom.png: {len(custom_entries)} tiles -> {w}x{h} ({cols}x{rows}), {fsize/1024:.1f} KiB")
        custom_meta = {
            "atlas_id": 5,
            "file": "atlas_custom.png",
            "tile_count": len(custom_entries),
            "width": w,
            "height": h,
            "cols": cols,
            "rows": rows,
            "bytes": fsize,
        }
        for key, col, row in placed:
            assert key not in index_map, f"Duplicate key {key}"
            index_map[key] = (5, col, row)
            base_lines.append(f"{key} 5 {col} {row}")

        with open(index_path, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(base_lines) + "\n")

        generate_prf_and_update_manifest(repo_root, index_map, out_dir, prf_path, custom_meta=custom_meta)
        # Update LICENSE-CC0.txt to mention Atlas 5 custom CC0 dedication
        lic_path = os.path.join(out_dir, "LICENSE-CC0.txt")
        if os.path.isfile(lic_path):
            lic = open(lic_path, "r", encoding="ascii").read()
            if "atlas_custom.png" not in lic:
                lic = lic.replace(
                    "and atlas_misc.png are derived strictly",
                    "atlas_misc.png (DCSS 0.35.0 CC0) and atlas_custom.png (CrawlBand original\n  bespoke 32x32 sprites in lib/xtra/dcss32/custom/, dedicated CC0 1.0) are strictly",
                )
                with open(lic_path, "w", encoding="ascii", newline="\n") as lf:
                    lf.write(lic)
        return

    # Full ingest mode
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

        atlas_specs = [
            (0, "atlas_dngn.png", curate_dngn_atlas(safe_files)),
            (1, "atlas_mon.png", curate_mon_atlas(safe_files)),
            (2, "atlas_item.png", curate_item_atlas(safe_files)),
            (3, "atlas_player.png", curate_player_atlas(safe_files)),
            (4, "atlas_misc.png", curate_misc_atlas(safe_files)),
        ]
        custom_entries = curate_custom_atlas(custom_dir)
        if custom_entries:
            atlas_specs.append((5, "atlas_custom.png", custom_entries))

        os.makedirs(out_dir, exist_ok=True)
        index_lines = [
            "# CrawlBand DCSS 0.35.0 CC0 + Custom 32x32 Tile Atlas Index",
            "# Format: <key> <atlas_id> <col> <row>",
            "# Atlases: 0=atlas_dngn.png 1=atlas_mon.png 2=atlas_item.png 3=atlas_player.png 4=atlas_misc.png 5=atlas_custom.png",
            "",
        ]
        index_map = {}
        atlas_meta = []
        for aid, fname, entries in atlas_specs:
            if aid < 5:
                for _, src_abs in entries:
                    if os.path.basename(src_abs) in unknown_set:
                        raise RuntimeError(f"LICENSE VIOLATION: {src_abs}")
            out_png = os.path.join(out_dir, fname)
            w, h, cols, rows, placed = build_atlas(magick_bin, out_png, entries)
            vw, vh = verify_png_header(out_png)
            assert (vw, vh) == (w, h)
            fsize = os.path.getsize(out_png)
            atlas_meta.append({
                "atlas_id": aid, "file": fname, "tile_count": len(entries),
                "width": w, "height": h, "cols": cols, "rows": rows, "bytes": fsize,
            })
            for key, col, row in placed:
                index_map[key] = (aid, col, row)
                index_lines.append(f"{key} {aid} {col} {row}")

        with open(index_path, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(index_lines) + "\n")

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
                "custom_cc0_tiles": len(custom_entries),
                "excluded_files_used": 0,
            },
            "atlases": atlas_meta,
            "total_atlas_bytes": sum(a["bytes"] for a in atlas_meta),
            "coverage": {},
        }
        with open(os.path.join(out_dir, "manifest.json"), "w", encoding="ascii", newline="\n") as mf:
            json.dump(manifest, mf, indent=2)
            mf.write("\n")

        generate_prf_and_update_manifest(repo_root, index_map, out_dir, prf_path)
    finally:
        if tmp_dir and not args.keep_tmp:
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
