#!/usr/bin/env python3
"""
FrogCrawl v0.1 + v0.2 Automated Sprite QA & 5x5 DCSS 0.35.0 Contact-Sheet Generator.

Pure Python 3 stdlib (zero external dependencies -- no Pillow / ImageMagick).

Features:
  1. Fail-fast technical QA assertions (per frogcrawl_ux_portal_and_ops.md §4.3):
     - Exact 32x32 8-bit RGBA PNG (color-type=6)
     - Hard binary alpha (no 1..239 semi-transparent halo pixels above y=25)
     - Safe bounding-box check (warns/fails on hard edge clipping)
     - Color-count budget (<= 28 unique opaque colors per sprite)
     - CC0-1.0 manifest & SHA-256 provenance verification across ALL manifest PNGs
  2. Real 5x5 DCSS 0.35.0 tile vignette compositing:
     - Loads native DCSS 0.35.0 floors, walls, monsters, and items directly
       from lib/xtra/dcss32/atlas_*.png + tiles_index.txt
     - Supports all v0.1 & v0.2 FrogCrawl biomes (Snow Castle, Lonely Mountain,
       Dragon's Lair, Numenor/Atlantis, R'lyeh, Olympus, Asgard, Pyramidal Mound,
       Mount Meru, Throne of Chaos, plus Camelot, Witch Wood, Crystal Castle, Dungeon)
     - Renders BOTH 2x nearest-neighbor and 1x native 5x5 vignettes, plus
       a dimmed fog-of-war 3x3 check and 2x isolated silhouette check
  3. Outputs labeled PNG contact sheet to docs/design/frogcrawl_v02_sprite_qa.png
     by default (or --release v0.1 / --release all / --out ...).
"""

import argparse
import hashlib
import json
import os
import shutil
import struct
import sys
import zlib

TILE_SIZE = 32

# Compact 5x7 uppercase/ASCII bitmap font (zero external font dependencies)
FONT_5X7 = {
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "_": ["00000", "00000", "00000", "00000", "00000", "00000", "11111"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    "[": ["01110", "01000", "01000", "01000", "01000", "01000", "01110"],
    "]": ["01110", "00010", "00010", "00010", "00010", "00010", "01110"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    "#": ["01010", "11111", "01010", "01010", "11111", "01010", "00000"],
    ",": ["00000", "00000", "00000", "00000", "00110", "00100", "01000"],
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
}


def decode_png_rgba(path):
    """Pure-Python PNG decoder returning (width, height, bit_depth, color_type, rgba_bytes)."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a valid PNG: {path}")

    pos = 8
    idat = bytearray()
    w = h = bit_depth = color_type = 0
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, bit_depth, color_type, _c, _f, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
            if interlace != 0:
                raise ValueError(f"Interlaced PNG unsupported: {path}")
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break

    if bit_depth != 8 or color_type not in (2, 6):
        raise ValueError(
            f"Unsupported PNG format (bit_depth={bit_depth}, color_type={color_type}): {path}"
        )

    raw = zlib.decompress(bytes(idat))
    bpp = 4 if color_type == 6 else 3
    stride = w * bpp
    recon = bytearray(h * stride)

    for y in range(h):
        ft = raw[y * (stride + 1)]
        row_in = raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)]
        r_out = y * stride
        for x in range(stride):
            v = row_in[x]
            a = recon[r_out + x - bpp] if x >= bpp else 0
            b = recon[r_out - stride + x] if y > 0 else 0
            c = recon[r_out - stride + x - bpp] if (x >= bpp and y > 0) else 0
            if ft == 0:
                p = v
            elif ft == 1:
                p = (v + a) & 0xFF
            elif ft == 2:
                p = (v + b) & 0xFF
            elif ft == 3:
                p = (v + ((a + b) >> 1)) & 0xFF
            elif ft == 4:
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                p = (v + pr) & 0xFF
            else:
                raise ValueError(f"Invalid PNG filter {ft}")
            recon[r_out + x] = p

    if color_type == 6:
        rgba = bytes(recon)
    else:
        rgba_buf = bytearray(w * h * 4)
        for i in range(w * h):
            rgba_buf[i * 4 : i * 4 + 3] = recon[i * 3 : i * 3 + 3]
            rgba_buf[i * 4 + 3] = 255
        rgba = bytes(rgba_buf)

    return w, h, bit_depth, color_type, rgba


def encode_png_rgba(width, height, rgba_bytes):
    """Pure-Python 8-bit RGBA PNG encoder."""
    assert len(rgba_bytes) == width * height * 4

    def chunk(ctype, data):
        body = ctype + data
        return (
            struct.pack(">I", len(data))
            + body
            + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        )

    stride = width * 4
    raw = bytearray((stride + 1) * height)
    for y in range(height):
        raw[y * (stride + 1)] = 0
        s0 = y * stride
        d0 = y * (stride + 1) + 1
        raw[d0 : d0 + stride] = rgba_bytes[s0 : s0 + stride]

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), level=6))
        + chunk(b"IEND", b"")
    )


class Canvas:
    """Simple pure-Python RGBA framebuffer with alpha compositing & bitmap text."""

    def __init__(self, width, height, bg=(14, 13, 18, 255)):
        self.w = width
        self.h = height
        r, g, b, a = bg
        self.buf = bytearray([r, g, b, a] * (width * height))

    def fill_rect(self, x0, y0, w, h, color):
        r, g, b, a = color
        x1 = min(self.w, x0 + w)
        y1 = min(self.h, y0 + h)
        x0 = max(0, x0)
        y0 = max(0, y0)
        if a == 255:
            row = bytes([r, g, b, 255]) * (x1 - x0)
            for y in range(y0, y1):
                off = (y * self.w + x0) * 4
                self.buf[off : off + len(row)] = row
        else:
            inv = 255 - a
            for y in range(y0, y1):
                for x in range(x0, x1):
                    off = (y * self.w + x) * 4
                    self.buf[off] = (r * a + self.buf[off] * inv) // 255
                    self.buf[off + 1] = (g * a + self.buf[off + 1] * inv) // 255
                    self.buf[off + 2] = (b * a + self.buf[off + 2] * inv) // 255
                    self.buf[off + 3] = 255

    def stroke_rect(self, x0, y0, w, h, color):
        self.fill_rect(x0, y0, w, 1, color)
        self.fill_rect(x0, y0 + h - 1, w, 1, color)
        self.fill_rect(x0, y0, 1, h, color)
        self.fill_rect(x0 + w - 1, y0, 1, h, color)

    def blit_tile(self, tile_rgba, dx, dy, scale=1, dim_factor=1.0):
        """Alpha-composite a 32x32 RGBA tile at (dx, dy) with nearest-neighbor scale."""
        for ty in range(TILE_SIZE):
            for tx in range(TILE_SIZE):
                so = (ty * TILE_SIZE + tx) * 4
                sr = tile_rgba[so]
                sg = tile_rgba[so + 1]
                sb = tile_rgba[so + 2]
                sa = tile_rgba[so + 3]
                if sa == 0:
                    continue
                if dim_factor < 0.999:
                    # Cool blue-slate fog-of-war tint matching DCSS unseen LOS
                    sr = int(sr * dim_factor * 0.88)
                    sg = int(sg * dim_factor * 0.93)
                    sb = int(min(255, sb * dim_factor * 1.08))
                inv = 255 - sa
                py0 = dy + ty * scale
                px0 = dx + tx * scale
                for sy in range(scale):
                    py = py0 + sy
                    if py < 0 or py >= self.h:
                        continue
                    row_off = py * self.w
                    for sx in range(scale):
                        px = px0 + sx
                        if px < 0 or px >= self.w:
                            continue
                        do = (row_off + px) * 4
                        if sa == 255:
                            self.buf[do] = sr
                            self.buf[do + 1] = sg
                            self.buf[do + 2] = sb
                            self.buf[do + 3] = 255
                        else:
                            self.buf[do] = (sr * sa + self.buf[do] * inv) // 255
                            self.buf[do + 1] = (sg * sa + self.buf[do + 1] * inv) // 255
                            self.buf[do + 2] = (sb * sa + self.buf[do + 2] * inv) // 255
                            self.buf[do + 3] = 255

    def draw_text(self, x, y, text, color=(240, 234, 220, 255), scale=1):
        cx = x
        for ch in text.upper():
            glyph = FONT_5X7.get(ch, FONT_5X7[" "])
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        self.fill_rect(cx + gx * scale, y + gy * scale, scale, scale, color)
            cx += 6 * scale

    def draw_corner_ticks(self, x, y, w, h, length, color):
        """Subtle corner ticks highlighting the center candidate tile without hiding edges."""
        # Top-left
        self.fill_rect(x, y, length, 1, color)
        self.fill_rect(x, y, 1, length, color)
        # Top-right
        self.fill_rect(x + w - length, y, length, 1, color)
        self.fill_rect(x + w - 1, y, 1, length, color)
        # Bottom-left
        self.fill_rect(x, y + h - 1, length, 1, color)
        self.fill_rect(x, y + h - length, 1, length, color)
        # Bottom-right
        self.fill_rect(x + w - length, y + h - 1, length, 1, color)
        self.fill_rect(x + w - 1, y + h - length, 1, length, color)


class DCSSAtlasBank:
    """Loads DCSS 0.35.0 tiles from lib/xtra/dcss32/atlas_*.png + tiles_index.txt."""

    ATLAS_FILES = {
        0: "atlas_dngn.png",
        1: "atlas_mon.png",
        2: "atlas_item.png",
        3: "atlas_player.png",
        4: "atlas_misc.png",
        5: "atlas_custom.png",
    }

    def __init__(self, dcss_dir):
        self.dcss_dir = dcss_dir
        self.index = {}
        self.atlases = {}
        self.tile_cache = {}

        idx_path = os.path.join(dcss_dir, "tiles_index.txt")
        with open(idx_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                key, aid, col, row = line.split()
                self.index[key] = (int(aid), int(col), int(row))

    def get_tile(self, key):
        if key in self.tile_cache:
            return self.tile_cache[key]
        if key not in self.index:
            raise KeyError(f"Tile key not found in tiles_index.txt: {key}")
        aid, col, row = self.index[key]
        if aid not in self.atlases:
            path = os.path.join(self.dcss_dir, self.ATLAS_FILES[aid])
            w, h, _bd, _ct, rgba = decode_png_rgba(path)
            self.atlases[aid] = (w, h, rgba)
        aw, _ah, rgba = self.atlases[aid]
        out = bytearray(TILE_SIZE * TILE_SIZE * 4)
        for ty in range(TILE_SIZE):
            so = ((row * TILE_SIZE + ty) * aw + col * TILE_SIZE) * 4
            do = ty * TILE_SIZE * 4
            out[do : do + TILE_SIZE * 4] = rgba[so : so + TILE_SIZE * 4]
        res = bytes(out)
        self.tile_cache[key] = res
        return res


# Authentic DCSS 0.35.0 5x5 biome environments for contact-sheet QA
# Each cell in the 5x5 grid is a list of tile keys drawn bottom-to-top.
# Cell (2, 2) has its base floor drawn first, then the candidate sprite on top.
BIOME_SCENES = {
    "camelot": {
        "label": "CAMELOT (DCSS VAULT+MARBLE)",
        "floor": "dngn/floor_marble",
        "floor_alt": "dngn/floor_cobble",
        "wall": "dngn/wall_vault",
        "neighbors": {
            (1, 1): ["mon/humanoids_vault_warden"],
            (3, 1): ["mon/humanoids_vault_guard"],
            (1, 3): ["item/armour_tower_shield1"],
            (3, 3): ["mon/humanoids_vault_sentinel"],
            (2, 0): ["dngn/door_closed"],
        },
    },
    "witch_wood": {
        "label": "WITCH WOOD (DCSS VINES+GRASS)",
        "floor": "dngn/floor_grass",
        "floor_alt": "dngn/floor_swamp",
        "wall": "dngn/wall_vines",
        "neighbors": {
            (1, 1): ["mon/unique_kirke"],
            (3, 1): ["mon/animals_redback"],
            (1, 3): ["mon/fungi_plants_thorn_hunter"],
            (3, 3): ["item/rune_swamp"],
            (2, 0): ["dngn/tree_mangrove"],
        },
    },
    "crystal_castle": {
        "label": "CRYSTAL CASTLE (DCSS CRYSTAL)",
        "floor": "dngn/floor_crystal",
        "floor_alt": "dngn/floor_glass",
        "wall": "dngn/wall_crystal",
        "neighbors": {
            (1, 1): ["mon/nonliving_crystal_guardian"],
            (3, 1): ["mon/eyes_glass_eye"],
            (1, 3): ["mon/eyes_shining_eye"],
            (3, 3): ["item/rune_vaults"],
            (2, 0): ["dngn/door_glass_closed"],
        },
    },
    "dungeon": {
        "label": "DUNGEON (DCSS STONE+DRAGONS)",
        "floor": "dngn/floor_stone",
        "floor_alt": "dngn/floor_depthstone",
        "wall": "dngn/wall_stone",
        "neighbors": {
            (1, 1): ["mon/dragons_fire_dragon"],
            (3, 1): ["mon/dragons_swamp_drake"],
            (1, 3): ["mon/humanoids_goblin"],
            (3, 3): ["mon/dragons_hydra1"],
            (2, 0): ["dngn/stair_down"],
        },
    },
    "snow_castle": {
        "label": "SNOW CASTLE (DCSS ICE+FROST)",
        "floor": "dngn/floor_snow",
        "floor_alt": "dngn/floor_ice",
        "wall": "dngn/wall_ice",
        "neighbors": {
            (1, 1): ["mon/humanoids_frost_giant"],
            (3, 1): ["mon/demons_ice_fiend"],
            (1, 3): ["mon/statues_ice_statue"],
            (3, 3): ["item/rune_cocytus"],
            (2, 0): ["dngn/tree_snow"],
        },
    },
    "lonely_mountain": {
        "label": "LONELY MOUNTAIN (DCSS GOLD+WYRM)",
        "floor": "dngn/floor_depthstone",
        "floor_alt": "dngn/floor_pebble",
        "wall": "dngn/wall_vein_gold",
        "neighbors": {
            (1, 1): ["mon/dragons_golden_dragon"],
            (3, 1): ["mon/humanoids_deep_dwarf"],
            (1, 3): ["item/gold_01"],
            (3, 3): ["item/rune_vaults"],
            (2, 0): ["dngn/stair_down"],
        },
    },
    "dragons_lair": {
        "label": "DRAGON'S LAIR (DCSS MAGMA+WYRM)",
        "floor": "dngn/floor_depthstone",
        "floor_alt": "dngn/floor_cobble",
        "wall": "dngn/wall_magma",
        "neighbors": {
            (1, 1): ["mon/unique_tiamat_red"],
            (3, 1): ["mon/dragons_fire_dragon"],
            (1, 3): ["mon/dragons_storm_dragon"],
            (3, 3): ["item/rune_gehenna"],
            (2, 0): ["dngn/lava_deep"],
        },
    },
    "sunken_atlantis": {
        "label": "NUMENOR/ATLANTIS (DCSS SHOALS)",
        "floor": "dngn/floor_limestone",
        "floor_alt": "dngn/floor_cobble",
        "wall": "dngn/wall_cobalt",
        "neighbors": {
            (1, 1): ["mon/demihumanoids_merfolk_avatar"],
            (3, 1): ["mon/aquatic_kraken_head"],
            (1, 3): ["mon/demihumanoids_merfolk_siren"],
            (3, 3): ["item/rune_shoals"],
            (2, 0): ["dngn/water_deep"],
        },
    },
    "rlyeh": {
        "label": "R'LYEH (DCSS ABYSS+ELDRITCH)",
        "floor": "dngn/floor_bmaus",
        "floor_alt": "dngn/floor_void",
        "wall": "dngn/wall_abyss",
        "neighbors": {
            (1, 1): ["mon/aberrations_tentacled_monstrosity"],
            (3, 1): ["mon/aberrations_nameless_horror"],
            (1, 3): ["mon/aberrations_screaming_refraction"],
            (3, 3): ["item/rune_abyss"],
            (2, 0): ["dngn/water_murky"],
        },
    },
    "olympus": {
        "label": "MOUNT OLYMPUS (DCSS MARBLE+STORM)",
        "floor": "dngn/floor_marble",
        "floor_alt": "dngn/floor_pedestal",
        "wall": "dngn/wall_marble",
        "neighbors": {
            (1, 1): ["mon/humanoids_titan"],
            (3, 1): ["mon/nonliving_ball_lightning"],
            (1, 3): ["mon/statues_lightning_spire"],
            (3, 3): ["item/rune_elven"],
            (2, 0): ["dngn/portal_arena"],
        },
    },
    "asgard": {
        "label": "ASGARD (DCSS SILVER+BIFROST)",
        "floor": "dngn/floor_cobalt",
        "floor_alt": "dngn/floor_marble",
        "wall": "dngn/wall_silver",
        "neighbors": {
            (1, 1): ["mon/humanoids_frost_giant"],
            (3, 1): ["mon/humanoids_ironbound_frostheart"],
            (1, 3): ["mon/holy_angel"],
            (3, 3): ["item/rune_dis"],
            (2, 0): ["dngn/gate_closed"],
        },
    },
    "pyramidal_mound": {
        "label": "PYRAMIDAL MOUND (DCSS TOMB)",
        "floor": "dngn/floor_limestone",
        "floor_alt": "dngn/floor_dirt",
        "wall": "dngn/wall_sandstone",
        "neighbors": {
            (1, 1): ["mon/undead_royal_mummy"],
            (3, 1): ["mon/demihumanoids_guardian_sphinx"],
            (1, 3): ["mon/nonliving_ushabti"],
            (3, 3): ["item/rune_tomb"],
            (2, 0): ["mon/animals_bennu"],
        },
    },
    "mount_meru": {
        "label": "MOUNT MERU (DCSS HOLY+DEVA)",
        "floor": "dngn/floor_marble",
        "floor_alt": "dngn/floor_rune",
        "wall": "dngn/wall_marble",
        "neighbors": {
            (1, 1): ["mon/holy_daeva"],
            (3, 1): ["mon/holy_seraph"],
            (1, 3): ["mon/holy_ophan"],
            (3, 3): ["item/rune_vaults"],
            (2, 0): ["mon/statues_lightning_spire"],
        },
    },
    "throne_of_chaos": {
        "label": "THRONE OF CHAOS (DCSS VOID+PAN)",
        "floor": "dngn/floor_void",
        "floor_alt": "dngn/floor_rune",
        "wall": "dngn/wall_abyss",
        "neighbors": {
            (1, 1): ["mon/unique_cerebov"],
            (3, 1): ["mon/demons_chaos_spawn1"],
            (1, 3): ["mon/unique_mnoleg"],
            (3, 3): ["item/rune_demonic"],
            (2, 0): ["dngn/portal_dungeon"],
        },
    },
}


def validate_sprite_png(path, expected_sha=None, max_colors=28):
    """Run §4.3 automated technical assertions on a single 32x32 RGBA PNG."""
    errors = []
    warnings = []

    with open(path, "rb") as f:
        raw_bytes = f.read()
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    if expected_sha and actual_sha != expected_sha:
        errors.append(f"sha256 mismatch (manifest={expected_sha[:10]}, disk={actual_sha[:10]})")

    w, h, bd, ct, rgba = decode_png_rgba(path)
    if (w, h) != (TILE_SIZE, TILE_SIZE):
        errors.append(f"dimensions {w}x{h} != 32x32")
    if bd != 8 or ct != 6:
        errors.append(f"PNG format bit_depth={bd} color_type={ct} (expected 8-bit RGBA)")

    opaque_colors = set()
    semi_halo = []
    min_x, min_y, max_x, max_y = 32, 32, -1, -1
    opaque_pixels = 0
    lum_sum = 0.0

    for y in range(h):
        for x in range(w):
            off = (y * w + x) * 4
            r, g, b, a = rgba[off : off + 4]
            if a >= 240:
                opaque_pixels += 1
                opaque_colors.add((r, g, b))
                lum_sum += 0.299 * r + 0.587 * g + 0.114 * b
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
            elif 1 <= a <= 239:
                if y < 25:
                    semi_halo.append((x, y, a))

    if semi_halo:
        errors.append(
            f"{len(semi_halo)} semi-transparent halo pixels outside y>=25 shadow zone (e.g. {semi_halo[0]})"
        )
    if len(opaque_colors) > max_colors:
        errors.append(
            f"{len(opaque_colors)} unique opaque colors exceeds budget ({max_colors})"
        )
    if opaque_pixels == 0:
        errors.append("sprite is completely empty")
    if min_x == 0 or max_x == 31 or min_y == 0 or max_y == 31:
        warnings.append(f"silhouette touches 0px outer border (bbox={min_x},{min_y}..{max_x},{max_y})")

    avg_lum = (lum_sum / opaque_pixels) if opaque_pixels else 0.0
    return {
        "rgba": rgba,
        "errors": errors,
        "warnings": warnings,
        "opaque_pixels": opaque_pixels,
        "unique_colors": len(opaque_colors),
        "avg_lum": avg_lum,
        "bbox": (min_x, min_y, max_x, max_y),
    }


def render_vignette_5x5(canvas, bank, biome_key, candidate_rgba, ox, oy, scale=1, dim_factor=1.0, grid_n=5):
    """Composite a 5x5 (or 3x3) DCSS 0.35.0 tile vignette with candidate_rgba in the center."""
    biome = BIOME_SCENES[biome_key]
    wall_tile = bank.get_tile(biome["wall"])
    floor_tile = bank.get_tile(biome["floor"])
    floor_alt = bank.get_tile(biome["floor_alt"])
    half = grid_n // 2
    center = half

    for gy in range(grid_n):
        for gx in range(grid_n):
            px = ox + gx * TILE_SIZE * scale
            py = oy + gy * TILE_SIZE * scale

            # Map 3x3 coords onto 5x5 biome coords
            bx = gx + (2 - half)
            by = gy + (2 - half)

            is_wall = (
                by == 0
                or bx == 0
                or (bx == 4 and by <= 2)
                or (by == 4 and bx in (0, 4))
            )
            if is_wall and (bx, by) not in biome["neighbors"]:
                canvas.blit_tile(wall_tile, px, py, scale=scale, dim_factor=dim_factor)
            else:
                fl = floor_alt if ((bx + by) % 2 == 1) else floor_tile
                canvas.blit_tile(fl, px, py, scale=scale, dim_factor=dim_factor)
                if (bx, by) in biome["neighbors"]:
                    for nk in biome["neighbors"][(bx, by)]:
                        canvas.blit_tile(
                            bank.get_tile(nk), px, py, scale=scale, dim_factor=dim_factor
                        )
                if gx == center and gy == center:
                    canvas.blit_tile(candidate_rgba, px, py, scale=scale, dim_factor=dim_factor)


def build_contact_sheet(
    dcss_dir,
    frogcrawl_dir,
    out_path,
    copy_to=None,
    strict_warnings=False,
    release="v0.2",
    include_shared=None,
):
    manifest_path = os.path.join(frogcrawl_dir, "manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    if manifest.get("license") != "CC0-1.0":
        raise SystemExit(f"FAIL: manifest license must be CC0-1.0, got {manifest.get('license')!r}")

    # Verify every PNG in frogcrawl_dir is tracked in manifest.json
    manifest_files = {s["file"] for s in manifest["sprites"]}
    disk_pngs = {fn for fn in os.listdir(frogcrawl_dir) if fn.endswith(".png")}
    untracked = disk_pngs - manifest_files
    missing = manifest_files - disk_pngs
    if untracked:
        raise SystemExit(f"FAIL: untracked PNGs in {frogcrawl_dir}: {sorted(untracked)}")
    if missing:
        raise SystemExit(f"FAIL: missing PNGs referenced in manifest.json: {sorted(missing)}")

    # Always audit ALL Tier-2 sprites in manifest.json; render cards matching `release`
    if include_shared is None:
        include_shared = release == "v0.1"

    all_audited = []
    cards = []
    total_errors = 0
    total_warnings = 0

    for entry in manifest["sprites"]:
        png_path = os.path.join(frogcrawl_dir, entry["file"])
        res = validate_sprite_png(png_path, expected_sha=entry.get("sha256"))
        total_errors += len(res["errors"])
        total_warnings += len(res["warnings"])
        entry_rel = entry.get("release", "v0.1")
        card = {
            "slug": entry["slug"],
            "title": entry["title"],
            "release": entry_rel,
            "tier_tag": f"TIER-2 {entry_rel.upper()}",
            "biome": entry["dcss_context"],
            "qa": res,
        }
        all_audited.append(card)
        if release == "all" or entry_rel == release:
            cards.append(card)

    if include_shared:
        shared_customs = [
            ("beholder", "Beholder (Reused)", "dungeon", os.path.join(dcss_dir, "custom", "beholder.png")),
            ("mirror_crystal", "Arcane Mirror (Reused)", "crystal_castle", os.path.join(dcss_dir, "custom", "mirror_crystal.png")),
        ]
        for slug, title, biome, path in shared_customs:
            if os.path.exists(path):
                res = validate_sprite_png(path, expected_sha=None)
                total_errors += len(res["errors"])
                total_warnings += len(res["warnings"])
                card = {
                    "slug": slug,
                    "title": title,
                    "release": "shared",
                    "tier_tag": "TIER-1 SHARED",
                    "biome": biome,
                    "qa": res,
                }
                all_audited.append(card)
                cards.append(card)

    # Print structured QA report to stdout
    print(
        f"[qa-sprite-sheet] Audited {len(all_audited)} sprites against DCSS 0.35.0 rules "
        f"(rendering {len(cards)} for release={release}):"
    )
    for c in all_audited:
        qa = c["qa"]
        status = "FAIL" if qa["errors"] else ("WARN" if qa["warnings"] else "PASS")
        print(
            f"  [{status:4s}] {c['slug']:20s} ({c['tier_tag']:13s}) "
            f"cols={qa['unique_colors']:2d} px={qa['opaque_pixels']:3d} "
            f"lum={qa['avg_lum']:5.1f} bbox={qa['bbox']}"
        )
        for err in qa["errors"]:
            print(f"         ERROR: {err}")
        for warn in qa["warnings"]:
            print(f"         WARN : {warn}")

    # Layout contact sheet: 2 columns x ceil(N/2) rows
    # Each card holds:
    #   - Header bar (title, tier tag, QA metrics)
    #   - Left:  2x nearest-neighbor 5x5 DCSS vignette (320 x 320)
    #   - Right: 1x native 5x5 DCSS vignette (160 x 160)
    #            + below it: 3x3 fog-of-war 1x (96 x 96) & 2x isolated sprite (64 x 64)
    bank = DCSSAtlasBank(dcss_dir)
    cols = 2
    rows = (len(cards) + cols - 1) // cols

    pad = 16
    card_pad = 12
    header_h = 34
    v2_size = 320  # 5x5 @ 2x
    v1_size = 160  # 5x5 @ 1x
    mid_gap = 12
    card_w = card_pad * 2 + v2_size + mid_gap + v1_size
    card_h = card_pad * 2 + header_h + v2_size

    banner_h = 56
    sheet_w = pad * 2 + cols * card_w + (cols - 1) * pad
    sheet_h = banner_h + pad * 2 + rows * card_h + (rows - 1) * pad

    canvas = Canvas(sheet_w, sheet_h, bg=(11, 10, 14, 255))

    # Top Banner
    banner_title = (
        f"FROGCRAWL {release.upper()} -- 5X5 DCSS 0.35.0 SPRITE QA CONTACT SHEET"
        if release != "all"
        else "FROGCRAWL V0.1+V0.2 -- 5X5 DCSS 0.35.0 SPRITE QA CONTACT SHEET"
    )
    banner_sub = (
        f"{len(cards)} BESPOKE TIER-2 CC0 SPRITES (9 BRANCH RUNES + 5 ICONIC BOSSES) | LEFT: 2X 5X5 DCSS | RIGHT: 1X 5X5 + FOG + 2X ISO"
        if release == "v0.2"
        else f"{len(cards)} SPRITES AUDITED AGAINST DCSS 0.35.0 | LEFT: 2X 5X5 DCSS | RIGHT: 1X 5X5 + FOG-OF-WAR + 2X ISO"
    )
    canvas.fill_rect(0, 0, sheet_w, banner_h, (19, 17, 24, 255))
    canvas.fill_rect(0, banner_h - 2, sheet_w, 2, (77, 139, 102, 255))
    canvas.draw_text(
        pad,
        12,
        banner_title,
        color=(121, 191, 149, 255),
        scale=2,
    )
    canvas.draw_text(
        pad,
        34,
        banner_sub,
        color=(180, 174, 165, 255),
        scale=1,
    )

    for idx, card in enumerate(cards):
        col_i = idx % cols
        row_i = idx // cols
        cx = pad + col_i * (card_w + pad)
        cy = banner_h + pad + row_i * (card_h + pad)

        qa = card["qa"]
        is_tier2 = card["tier_tag"].startswith("TIER-2")
        border_col = (77, 139, 102, 255) if is_tier2 else (130, 110, 185, 255)
        if qa["errors"]:
            border_col = (210, 65, 75, 255)

        # Card surface
        canvas.fill_rect(cx, cy, card_w, card_h, (20, 18, 25, 255))
        canvas.stroke_rect(cx, cy, card_w, card_h, border_col)

        # Card header
        hx = cx + card_pad
        hy = cy + card_pad
        title_col = (242, 234, 220, 255)
        badge_col = (121, 191, 149, 255) if is_tier2 else (189, 164, 245, 255)
        canvas.draw_text(hx, hy, f"{card['title']}", color=title_col, scale=2)

        status_str = "FAIL" if qa["errors"] else ("WARN" if qa["warnings"] else "PASS")
        status_col = (
            (235, 85, 95, 255)
            if qa["errors"]
            else ((240, 190, 80, 255) if qa["warnings"] else (121, 191, 149, 255))
        )
        meta_line = (
            f"{card['tier_tag']} | {BIOME_SCENES[card['biome']]['label']} | "
            f"{qa['unique_colors']}C LUM:{int(round(qa['avg_lum']))} [{status_str}]"
        )
        canvas.draw_text(hx, hy + 18, meta_line, color=status_col, scale=1)

        # Left panel: 2x nearest-neighbor 5x5 DCSS vignette (320x320)
        v2x = hx
        v2y = hy + header_h
        render_vignette_5x5(
            canvas, bank, card["biome"], qa["rgba"], v2x, v2y, scale=2, dim_factor=1.0, grid_n=5
        )
        canvas.stroke_rect(v2x - 1, v2y - 1, v2_size + 2, v2_size + 2, (52, 48, 62, 255))
        # Subtle emerald corner ticks on center tile (2,2) so candidate stands out for QA
        canvas.draw_corner_ticks(
            v2x + 2 * 64, v2y + 2 * 64, 64, 64, 7, (121, 191, 149, 185)
        )

        # Right-top panel: 1x native 5x5 DCSS vignette (160x160)
        v1x = v2x + v2_size + mid_gap
        v1y = v2y
        render_vignette_5x5(
            canvas, bank, card["biome"], qa["rgba"], v1x, v1y, scale=1, dim_factor=1.0, grid_n=5
        )
        canvas.stroke_rect(v1x - 1, v1y - 1, v1_size + 2, v1_size + 2, (52, 48, 62, 255))
        canvas.draw_text(v1x + 2, v1y + v1_size + 6, "1X NATIVE 5X5", color=(158, 152, 146, 255), scale=1)

        # Right-bottom-left: 3x3 dimmed fog-of-war (96x96)
        fx = v1x
        fy = v1y + v1_size + 22
        render_vignette_5x5(
            canvas, bank, card["biome"], qa["rgba"], fx, fy, scale=1, dim_factor=0.45, grid_n=3
        )
        canvas.stroke_rect(fx - 1, fy - 1, 98, 98, (52, 48, 62, 255))
        canvas.draw_text(fx, fy + 102, "FOG-OF-WAR 1X", color=(136, 150, 175, 255), scale=1)

        # Right-bottom-right: 2x isolated sprite on slate checkerboard (64x64)
        ix = fx + 96 + 8
        iy = fy
        # Subtle 8px checkerboard to expose any stray alpha pixels
        for cy_i in range(0, 64, 8):
            for cx_i in range(0, 64, 8):
                chk = (26, 24, 34, 255) if ((cx_i // 8 + cy_i // 8) % 2 == 0) else (34, 31, 44, 255)
                canvas.fill_rect(ix + cx_i, iy + cy_i, 8, 8, chk)
        canvas.blit_tile(qa["rgba"], ix, iy, scale=2, dim_factor=1.0)
        canvas.stroke_rect(ix - 1, iy - 1, 66, 66, (52, 48, 62, 255))
        canvas.draw_text(ix, iy + 70, "2X ISO", color=(158, 152, 146, 255), scale=1)
        canvas.draw_text(ix, iy + 82, f"PX:{qa['opaque_pixels']}", color=badge_col, scale=1)
        canvas.draw_text(ix, iy + 94, f"C :{qa['unique_colors']}/28", color=badge_col, scale=1)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    png_data = encode_png_rgba(sheet_w, sheet_h, bytes(canvas.buf))
    with open(out_path, "wb") as f:
        f.write(png_data)
    print(f"[qa-sprite-sheet] Wrote {sheet_w}x{sheet_h} contact sheet ({len(png_data)} bytes) -> {out_path}")

    if copy_to:
        os.makedirs(os.path.dirname(os.path.abspath(copy_to)), exist_ok=True)
        shutil.copy2(out_path, copy_to)
        print(f"[qa-sprite-sheet] Copied contact sheet -> {copy_to}")

    if total_errors > 0 or (strict_warnings and total_warnings > 0):
        print(f"[qa-sprite-sheet] FAILED: {total_errors} errors, {total_warnings} warnings")
        sys.exit(1)
    print(f"[qa-sprite-sheet] ALL CHECKS PASSED ({total_errors} errors, {total_warnings} warnings)")


def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(
        description="Validate FrogCrawl v0.1+v0.2 sprites and render 5x5 DCSS 0.35.0 QA contact sheet."
    )
    ap.add_argument(
        "--dcss-dir",
        default=os.path.join(repo_root, "lib", "xtra", "dcss32"),
    )
    ap.add_argument(
        "--frogcrawl-dir",
        default=os.path.join(repo_root, "lib", "xtra", "dcss32", "frogcrawl"),
    )
    ap.add_argument(
        "--release",
        choices=("v0.1", "v0.2", "all"),
        default="v0.2",
        help="Which sprite release wave to render on the contact sheet (all sprites are always audited).",
    )
    ap.add_argument(
        "--verify-all",
        action="store_true",
        help="Shortcut for --release all --strict-warnings.",
    )
    ap.add_argument(
        "--out",
        default=None,
        help="Output PNG path (defaults to docs/design/frogcrawl_<release>_sprite_qa.png).",
    )
    ap.add_argument(
        "--copy-to",
        default=None,
        help="Optional secondary path to copy the rendered contact sheet PNG.",
    )
    ap.add_argument(
        "--strict-warnings",
        action="store_true",
        help="Exit non-zero if any sprite triggers a bounding-box warning.",
    )
    args = ap.parse_args()
    release = "all" if args.verify_all else args.release
    strict = args.strict_warnings or args.verify_all
    if args.out:
        out_path = args.out
    elif release == "v0.1":
        out_path = os.path.join(repo_root, "docs", "design", "frogcrawl_v01_sprite_qa.png")
    elif release == "all":
        out_path = os.path.join(repo_root, "docs", "design", "frogcrawl_all_sprite_qa.png")
    else:
        out_path = os.path.join(repo_root, "docs", "design", "frogcrawl_v02_sprite_qa.png")

    build_contact_sheet(
        args.dcss_dir,
        args.frogcrawl_dir,
        out_path,
        copy_to=args.copy_to,
        strict_warnings=strict,
        release=release,
    )


if __name__ == "__main__":
    main()
