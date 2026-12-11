#!/usr/bin/env python3
"""
FrogCrawl v0.1 + v0.2 Bespoke 32x32 CC0 Pixel Art Sprite Generator (Tier 2).

Generates all 25 hand-crafted 32x32 RGBA PNG sprites (11 v0.1 + 14 v0.2)
matched strictly to DCSS 0.35.0's 32x32 pixel-art house style:
  - Hard binary alpha (0 or 255) on all silhouettes (zero anti-aliased fringe)
  - Grounded contact shadow rgba(6, 8, 14, 205) restricted to y=25..30
  - Crisp 1px #0a080e dark silhouette outline via auto_outline + internal seams
  - 45-degree top-left directional lighting & 3-4 stop earthy fantasy ramps
  - <= 28 unique opaque colors per sprite

Outputs the 25 PNGs plus a CC0 1.0 provenance manifest (manifest.json) to
lib/xtra/dcss32/frogcrawl/.

All generated sprites are dedicated to the Public Domain under CC0 1.0.
Pure Python 3 stdlib (zero external dependencies).
"""

import argparse
import hashlib
import json
import os
import struct
import zlib

TILE_SIZE = 32
OUTLINE_COLOR = (10, 8, 14, 255)
SHADOW_COLOR = (6, 8, 14, 205)


def encode_rgba_png(width, height, rgba_bytes):
    """Pure-Python 8-bit RGBA (color-type=6) PNG encoder."""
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
    compressed = zlib.compress(bytes(raw), level=9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )


def hex_rgba(h, a=255):
    h = h.lstrip("#")
    if len(h) == 8:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16))
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def render_grid(grid, palette, auto_outline=True, outline_color=OUTLINE_COLOR):
    """
    Render a 32x32 ASCII pixel-art grid into 32x32 RGBA bytes.
    Reserved tokens:
      '.' or ' ': transparent (0, 0, 0, 0)
      'k': crisp 1px dark outline (#0a080e, 255)
      '_': DCSS ground contact shadow (6, 8, 14, 205)
    """
    assert len(grid) == TILE_SIZE, f"Expected 32 rows, got {len(grid)}"
    for i, row in enumerate(grid):
        assert len(row) == TILE_SIZE, f"Row {i} has len {len(row)}, expected 32: {row!r}"

    pal = {
        ".": (0, 0, 0, 0),
        " ": (0, 0, 0, 0),
        "k": outline_color,
        "_": SHADOW_COLOR,
    }
    for ch, col in palette.items():
        pal[ch] = hex_rgba(col) if isinstance(col, str) else col

    px = [[(0, 0, 0, 0)] * TILE_SIZE for _ in range(TILE_SIZE)]
    is_body = [[False] * TILE_SIZE for _ in range(TILE_SIZE)]
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch not in pal:
                raise KeyError(f"Undefined palette char {ch!r} at ({x},{y})")
            c = pal[ch]
            px[y][x] = c
            if ch not in (".", " ", "_", "k") and c[3] >= 240:
                is_body[y][x] = True

    if auto_outline:
        for y in range(TILE_SIZE):
            for x in range(TILE_SIZE):
                if px[y][x][3] == 0 or grid[y][x] == "_":
                    if (
                        (x > 0 and is_body[y][x - 1])
                        or (x < TILE_SIZE - 1 and is_body[y][x + 1])
                        or (y > 0 and is_body[y - 1][x])
                        or (y < TILE_SIZE - 1 and is_body[y + 1][x])
                    ):
                        px[y][x] = outline_color

    buf = bytearray(TILE_SIZE * TILE_SIZE * 4)
    off = 0
    for y in range(TILE_SIZE):
        for x in range(TILE_SIZE):
            r, g, b, a = px[y][x]
            buf[off] = r
            buf[off + 1] = g
            buf[off + 2] = b
            buf[off + 3] = a
            off += 4
    return bytes(buf)


# ============================================================================
# 11 BESPOKE FROGCRAWL v0.1 32x32 PIXEL-ART SPRITES (DCSS 0.35.0 STYLE)
# ============================================================================

SPRITE_META = {}
SPRITES = {}


def register_sprite(
    slug, title, category, role, grounding, dcss_context, palette, grid, release="v0.1"
):
    SPRITE_META[slug] = {
        "slug": slug,
        "file": f"{slug}.png",
        "title": title,
        "category": category,
        "role": role,
        "release": release,
        "grounding": grounding,
        "dcss_context": dcss_context,
        "tier": 2,
        "license": "CC0-1.0",
    }
    SPRITES[slug] = (palette, grid)


# ----------------------------------------------------------------------------
# #1: ARTHUR PENDRAGON (Camelot Boss)
# Crowned silver-and-royal-blue plate sovereign wielding radiant Excalibur
# with wide flowing crimson mantle, matched to DCSS vault_warden proportions.
# ----------------------------------------------------------------------------
register_sprite(
    slug="arthur_pendragon",
    title="Arthur Pendragon",
    category="Branch 1: Camelot",
    role="Camelot Final Boss",
    grounding="standing",
    dcss_context="camelot",
    palette={
        "1": "#333a47",  # steel plate deep shadow
        "2": "#586478",  # steel plate mid-shadow
        "3": "#8b99b0",  # silver plate midtone
        "4": "#c2cfe0",  # silver plate highlight
        "5": "#eaf2fc",  # specular steel glint
        "b": "#172b54",  # royal blue deep shadow
        "B": "#264787",  # royal blue tabard mid
        "u": "#446cb5",  # royal blue highlight
        "g": "#855b12",  # royal gold shadow
        "G": "#cfa030",  # royal gold mid
        "y": "#f2d872",  # royal gold crown/hilt bright
        "r": "#52101a",  # crimson mantle shadow
        "R": "#8c1b2b",  # crimson mantle mid
        "c": "#bf3243",  # crimson mantle highlight
        "f": "#d4ad8e",  # noble face skin
        "e": "#5cbef2",  # Excalibur radiant cyan edge
        "w": "#f2fbff",  # Excalibur pure blade glint
    },
    grid=[
        "................................",
        "................................",
        "...........y..y..y........w.....",
        "...........GyGyGyG.......ew.....",
        "...........gGGGGGg.......ew.....",
        "...........4322211.......ew.....",
        "..........43kfkfk11......ew.....",
        "..........32kfffk11......ew.....",
        "...........3222211.......ew.....",
        ".......cRR454gg432RRc....ew.....",
        "......cRR443uBBu232RRc...ew.....",
        ".....cRR432uBGGbu212RRc..ew.....",
        "....cRR4321uBGGbu1122RRc.ew.....",
        "....cR3321kuBuBbuk122RRcyGGy....",
        "...cRR321k.uBuBbu.k342RR.Gy.....",
        "...cRR21k..gGGGGg..k43RR.gG.....",
        "...rRR21..43uBbu21..k2Rr........",
        "...rRR1...32uBbu21...RRr........",
        "...rRR....32uBbu21...RRr........",
        "...rRR....32uBbu11...RRr........",
        "...rRR....321kk111...RRr........",
        "...rRR....432..221...RRr........",
        "...rRR....3G2..2G1...RRr........",
        "...rRR....321..211...RRr........",
        "...rRR....431..211...RRr........",
        "...rrr....321..211...rrr........",
        ".........4321..2111.............",
        "........43221..21111............",
        "........32111..11111............",
        ".......______________...........",
        "........____________............",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #2: SHELOB, SPIDER OF DARKNESS (Witch Wood Boss)
# Hulking 3/4 obsidian-violet broodmother with towering glossy ridged abdomen,
# 8 widely splayed barbed jointed legs, 8 blazing crimson eyes, venom fangs.
# ----------------------------------------------------------------------------
register_sprite(
    slug="shelob",
    title="Shelob, Spider of Darkness",
    category="Branch 2: Witch Wood",
    role="Witch Wood Boss",
    grounding="standing",
    dcss_context="witch_wood",
    palette={
        "1": "#181121",  # obsidian shadow
        "2": "#2d2040",  # deep plum-violet chitin
        "3": "#4b3666",  # broodmother violet mid
        "4": "#6e5291",  # carapace ridge highlight
        "5": "#9879bd",  # glossy specular highlight
        "s": "#6e1428",  # dorsal crimson marking dark
        "r": "#cc1e38",  # crimson dorsal stripe / eye
        "R": "#ff455e",  # blazing crimson eye bright
        "p": "#ffa8b4",  # eye pinpoint glint
        "f": "#cfc7ba",  # chitin fang base
        "v": "#389c4c",  # venom mid green
        "V": "#92f582",  # glistening venom drop
    },
    grid=[
        "................................",
        "................................",
        ".................34432..........",
        "................4554321.........",
        "........43.....454r43221........",
        ".......432....443rsr32211.......",
        "......32.21..4432rsr222111......",
        "....432..21..43222r222111.34....",
        "...43.21.21..33222221111.3221...",
        "..32..21..21.k322221111k21..21..",
        "..21..2...21k4433222111k1...21..",
        "..2.......k45433222111k21....1..",
        ".....432.k443222211122k..21.....",
        "....32.2k332R1R22R1R112k..21....",
        "...32..2k321pR1RR1Rp112k...21...",
        "..32...k22121R1kk1R1211k....21..",
        "..21..3k212211kkkk11212k32...1..",
        "..2..32.k21fkffkkffkf1k..21.....",
        "....32..21.fVkk..kkVf.1...21....",
        "...32...21..v......v..12...21...",
        "...21..321..V......V..121..21...",
        "...2...21..21......12..21...1...",
        "......32...21......12...21......",
        "......21...2........1...21......",
        ".....321...1........1...121.....",
        ".....21..................21.....",
        "....21....................12....",
        "...._______________________.....",
        "....._____________________......",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #3: BRAMBLE RUNE (Witch Wood Rune)
# Organic thorny emerald-and-silver knotted briar wreath around a dark mossy
# heartstone bearing an angular glowing pale-witchlight forked rune sigil.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_bramble",
    title="Bramble Rune",
    category="Branch 2: Witch Wood",
    role="Witch Wood Rune of Zot",
    grounding="centered",
    dcss_context="witch_wood",
    palette={
        "1": "#14301d",  # deep briar shadow
        "2": "#255735",  # dark thorn vine
        "3": "#3d8252",  # emerald briar mid
        "4": "#64ad77",  # sunlit vine highlight
        "s": "#707d8a",  # silver thorn shadow
        "S": "#c2cfd9",  # silver thorn bright
        "d": "#101e17",  # dark mossy heartstone
        "m": "#1b3326",  # inner stone mid
        "g": "#52cc8a",  # witchlight glow outer
        "G": "#9ef2c2",  # witchlight rune mid
        "w": "#e8fff2",  # pale witchlight core
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "...............S................",
        "...........S..432...............",
        "..........43223432S.............",
        "........S4321dmmd321............",
        ".......4321ddmgmmd211S..........",
        "......S32ddmGgmmgGmd221.........",
        "......421dmGwGmmGwGmd211S.......",
        ".....S321dmmGwGGwGmmd211........",
        "......321dmmmGwGwmmmd221........",
        ".....S321dmmmgGwgmmmd211S.......",
        "......321dmmGgGwGgmd2211........",
        "......421dmmGmmGwGmd211.........",
        ".....S321ddmGmmGwmdd211S........",
        ".......321ddmmgGgmdd211.........",
        ".......S221dddmgmdd221..........",
        "........2211dddmdd221S..........",
        ".........S2211223211............",
        "...........S32211S..............",
        "..............21................",
        "...............S................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #4: DIAMOND DRAGON (Crystal Castle Boss)
# Majestic 3/4-left faceted diamond great wyrm with bold horned dragon head,
# open toothed jaw, swept crystal-ribbed wings, prismatic glints, razor tail.
# ----------------------------------------------------------------------------
register_sprite(
    slug="diamond_dragon",
    title="Diamond Dragon",
    category="Branch 3: Crystal Castle",
    role="Crystal Castle Final Boss",
    grounding="standing",
    dcss_context="crystal_castle",
    palette={
        "1": "#214059",  # deep crystal shadow facet
        "2": "#3f6f91",  # ice-blue facet mid-shadow
        "3": "#70a8cc",  # crystalline cyan mid
        "4": "#aedbf2",  # bright faceted white-cyan
        "5": "#e6f8ff",  # pure diamond ridge
        "w": "#ffffff",  # razor specular glint
        "v": "#64489e",  # prismatic violet facet dark
        "V": "#ab8af0",  # prismatic violet refraction
        "c": "#4adcf0",  # prismatic cyan refraction
        "e": "#ff457a",  # fierce ruby-prism eye
    },
    grid=[
        "................................",
        "................................",
        "..........5.........w5.w5.......",
        ".........54.....w5.54c5432......",
        "......5..432...543k43c43211.....",
        ".....54.4321..54V3k43V32111.....",
        "...543244321.5432k43c22111......",
        "..54e4332211.432k4322111........",
        "..4332211221.32k432211..........",
        "...kwwk11121k2k432211...........",
        "....k221k121kk432111............",
        ".....k11k2432k332111............",
        "........45w43k23211.............",
        ".......454321k234321............",
        "......4543211k4543211...........",
        ".....4543211k245w43211..........",
        "....45321k21k244c32211......w...",
        "...4321..k21k243V22211.....54...",
        "...w21...k21.4322221111...543...",
        ".........432.43212211111.5432...",
        "........4321.4321122111144321...",
        ".......4321..3211.1221124321....",
        "......4321...3211..22114321.....",
        "......321....321...2213321......",
        ".....4321....321...221221.......",
        ".....321....4321...3211.........",
        "....5421....3211..4321..........",
        "....w311...w211...w211..........",
        "...._____________________.......",
        ".....___________________........",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #5: CRYSTAL RUNE (Crystal Castle Rune)
# Bold faceted octahedral ice-diamond prism rune with crisp planar shadow
# facets and glowing inner violet-cyan refracted runic glyph, centered y=15-16.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_crystal",
    title="Crystal Rune",
    category="Branch 3: Crystal Castle",
    role="Crystal Castle Rune of Zot",
    grounding="centered",
    dcss_context="crystal_castle",
    palette={
        "1": "#1d3d59",  # deep ice shadow facet
        "2": "#386c94",  # mid-dark crystal facet
        "3": "#6ba8cf",  # light crystal blue
        "4": "#b2e2fa",  # bright ice facet
        "5": "#e8f8ff",  # specular diamond rim
        "w": "#ffffff",  # pinpoint glint
        "v": "#4c2c8a",  # inner violet shadow
        "V": "#9566eb",  # inner violet refraction
        "p": "#d5b5ff",  # bright lavender glint
        "c": "#4ce3ff",  # cyan core refraction
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "...............w................",
        "..............542...............",
        ".............54421..............",
        "............5443211.............",
        "...........5443k2211............",
        "..........5433cV22111...........",
        ".........5433cVpV22111..........",
        "........5433cVwVpV22111.........",
        ".......54332kVcVpVv22111........",
        "......543322cVcVwVv221111.......",
        "......443222cVpVwVv221111.......",
        "......343222vVcVpVv221111.......",
        ".......33222vVcVcVv21111........",
        "........32222vVwVv22111.........",
        ".........32222vVv22111..........",
        "..........2222kv22111...........",
        "...........222222111............",
        "............2222111.............",
        ".............22211..............",
        "..............221...............",
        "...............1................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #6: FAIRY (v0.1 Species Base)
# Luminous winged Fey base hovering at y=4..24 above detached oval ground
# shadow at y=27..29; graceful 4-lobed veined iridescent wings, earthy tunic.
# ----------------------------------------------------------------------------
register_sprite(
    slug="fairy_player",
    title="Fairy (Species Base)",
    category="v0.1 Species",
    role="Playable Fairy Base Sprite",
    grounding="floating",
    dcss_context="witch_wood",
    palette={
        "1": "#1a4029",  # leaf tunic deep shadow
        "2": "#2f6b47",  # emerald leaf tunic mid
        "3": "#52996c",  # tunic highlight
        "4": "#84c496",  # bright petal trim
        "s": "#b0866b",  # skin shadow
        "S": "#deb89c",  # skin highlight
        "h": "#8f6318",  # golden hair shadow
        "H": "#d4a63f",  # golden hair bright
        "a": "#2c6475",  # wing dark vein teal
        "b": "#63b2bf",  # wing gossamer mid
        "c": "#b2e8e3",  # wing gossamer bright
        "v": "#b494e8",  # iridescent lavender fleck
        "w": "#eefcff",  # crisp fairy dust glint
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "..............w.................",
        ".............HHH................",
        ".....bb.....HSSSh.....bb........",
        "....bcvb....HSsSh....bvcb.......",
        "...bcwccb...hSSsh...bccwcb......",
        "...bccccab..14321..baccccb......",
        "...acccbaab.43321.baabccca......",
        "....abccbaa4332211aabccba.......",
        ".....aaaaak3343211kaaaaa........",
        "........aakS33221Skaa...........",
        ".....abcbk..33221..kbcba........",
        "....abccba..43221..abccba.......",
        "....acvcba..33221..abcvca.......",
        ".....abbba..32121..abbba........",
        "......aaa...32121...aaa.........",
        "...........4321211..............",
        "...........321.121..............",
        "............Ss.sS...............",
        "............Ss.sS...............",
        "............21.12...............",
        "................................",
        "..........w.....................",
        ".....................w..........",
        "................................",
        "...........__________...........",
        ".........______________.........",
        "...........__________...........",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #7: DRAGON HATCHLING (XL 1-7 Species Form)
# Compact, fierce emerald-jade & bronze fledgling dragonet with distinct
# left-facing horned head, clear open snout, stubby veined wings, curled tail.
# ----------------------------------------------------------------------------
register_sprite(
    slug="dragon_hatchling",
    title="Dragon Hatchling (XL 1)",
    category="v0.1 Species",
    role="XL-Evolving Dragon (Hatchling Stage)",
    grounding="standing",
    dcss_context="dungeon",
    palette={
        "1": "#173620",  # deep jade scale shadow
        "2": "#2a5e39",  # emerald scale dark
        "3": "#448a55",  # emerald scale mid
        "4": "#70b87a",  # bright scale ridge
        "b": "#734d1d",  # bronze belly shadow
        "B": "#b88435",  # warm bronze belly plate
        "g": "#e6c770",  # belly highlight
        "h": "#d6cab4",  # bone horn / fangs / claws
        "w": "#244732",  # wing membrane dark
        "W": "#498761",  # wing membrane light
        "e": "#ffd242",  # bright amber eye
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "...............43....43.........",
        ".........h....4WW3..4WW3........",
        "........4h...4WWw2k3WWw2........",
        "......4432...3Ww12k2Ww12........",
        ".....4e4321..2w11k22112.........",
        "....4332211..k343k2111..........",
        ".....khhk21..43322111...........",
        ".......k321.43gB32211...........",
        "........32143gBB32211...........",
        ".......432k43gBb32211...........",
        ".......321.33Bb322111....4......",
        "......321..33Bb322111...43......",
        "......h1...32b2322111..432......",
        "...........322123211114321......",
        "..........4321..321114321.......",
        "..........3211..22113321........",
        "..........221...2211221.........",
        ".........321....321.............",
        "........hh1....hh1..............",
        "......._________________........",
        "........_______________.........",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #8: ELDER GREAT WYRM (XL 21+ Species Form)
# Monumental ancient imperial-crimson & burnished-gold great wyrm with fierce
# left-facing fanged dragon head, sweeping twin gold crown horns, massive
# dark-ribbed wings arching wide to upper-right, armored belly, spiked tail.
# ----------------------------------------------------------------------------
register_sprite(
    slug="dragon_elder_wyrm",
    title="Elder Great Wyrm (XL 21+)",
    category="v0.1 Species",
    role="XL-Evolving Dragon (Elder Wyrm Stage)",
    grounding="standing",
    dcss_context="dungeon",
    palette={
        "1": "#3b1017",  # imperial crimson deep
        "2": "#6b1b24",  # dark dragon crimson
        "3": "#9c2b34",  # imperial crimson mid
        "4": "#cc474b",  # crimson ridge highlight
        "g": "#784e0e",  # ancient gold shadow
        "G": "#bf851d",  # ancient gold mid
        "y": "#ebc146",  # burnished gold crown/belly
        "Y": "#fff09e",  # gold specular glint
        "m": "#331e17",  # leathery wing membrane dark
        "M": "#633928",  # leathery wing membrane mid
        "f": "#ff8e1c",  # furnace amber glow
        "w": "#efe8d8",  # ivory fangs / talons
    },
    grid=[
        "................................",
        "................................",
        ".........Y.........Y..44.4......",
        "........Gy....Y...4Gy4MM4M3.....",
        ".....Y..gG...4Gy..3GMMMMMm21....",
        "....Gy.432..4GMM3k4MMMmMMm211...",
        "...4gG44321.3MMm2k3MMmkMm2111...",
        "..443Y42211.2Mm1k43Mmk2m2111....",
        "..443221111k2m1k432m2k2111......",
        "..kwfwk1111k11k433221111........",
        "...k2fk2211k1k443yG3211.........",
        ".....k23321kk443yGG3211.........",
        "......443221k33yGGg32211........",
        ".....433211k33yGGGg32211........",
        "....4321..k33yGGgg322111........",
        "...4321...k3yGGg3322111.....Y...",
        "...w21....k3yGGg33221111...Gy...",
        "..........33yGGg33221111..432...",
        ".........433yGgg33221111.4321...",
        "........4322kgg3322211114321....",
        ".......4321.k33322111114321.....",
        ".......321..k3321221114321......",
        "......4321...321122113321.......",
        "......3211...22112211221........",
        ".....4321....321.2211...........",
        ".....3211....321.3211...........",
        "....43211...4321.3211...........",
        "...ww211...ww211.ww11...........",
        "...________________________.....",
        "....______________________......",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #9: SHATTERED ALTAR (Kimchi Altar Smashing)
# Wide carved stone altar slab split cleanly down the middle with tilted
# broken slab halves, stepped dais rubble, and rising violet-gold sparks.
# ----------------------------------------------------------------------------
register_sprite(
    slug="shattered_altar",
    title="Shattered Altar",
    category="Gods & Systems",
    role="Kimchi Altar Smashing Terrain",
    grounding="standing",
    dcss_context="dungeon",
    palette={
        "1": "#23252e",  # deep stone shadow / crack
        "2": "#404552",  # dark stone mid
        "3": "#686f80",  # carved altar stone mid
        "4": "#959db0",  # stone bevel highlight
        "5": "#c4cbd9",  # chipped stone top glint
        "v": "#663cb8",  # divine residue violet
        "V": "#b282ff",  # bright residue violet
        "g": "#cc8d1f",  # divine spark gold
        "y": "#ffe875",  # spark bright core
        "w": "#ffffff",  # arcane crackle pinpoint
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "...............V................",
        "..............VwV...............",
        "...........y...v................",
        "..............vV..g.............",
        "............V..v..y.............",
        ".............v.v................",
        ".....5544332..v..33455..........",
        "....54433221.vV.3322211.........",
        "...5433222111.V.22221111........",
        "...4322221111.k.22211111........",
        "....k32211111.g.111111k.........",
        ".....4322111k.y.k11111..........",
        ".....3322111k.V.k21111..........",
        ".....322211k.vV..k2111..........",
        ".....322211k.v...k2111..........",
        "....4322211k....k221111.........",
        "...443222111....22211111........",
        "..43322211111..3222111111.......",
        "..32221111111..2221111111.......",
        "...221111111....11111111........",
        ".......432.......321............",
        "...43..321..43...211...32.......",
        "..321..21..321....11..211.......",
        "..21.......21.........11........",
        "..___________________________...",
        "..._________________________....",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #10: REFORGE ANVIL (Dungeon Feature)
# Heavy dark-iron runed smithing anvil with pointed horn, glowing amber rune
# inlay, and carved oak/stone pedestal with crisp iron-to-wood seam.
# ----------------------------------------------------------------------------
register_sprite(
    slug="reforge_anvil",
    title="Reforge Anvil",
    category="Gods & Systems",
    role="Artifact Reforging Dungeon Feature",
    grounding="standing",
    dcss_context="camelot",
    palette={
        "1": "#1f232b",  # forged iron deep shadow
        "2": "#383f4d",  # dark iron shadow
        "3": "#5c667a",  # wrought iron midtone
        "4": "#8c98b0",  # hammered steel highlight
        "5": "#cad5e8",  # specular anvil face
        "r": "#b54c0e",  # glowing rune outer ember
        "o": "#f28e1c",  # glowing amber rune mid
        "y": "#ffea78",  # glowing rune hot core
        "a": "#362012",  # oak stump pedestal shadow
        "b": "#5c3820",  # oak pedestal mid
        "c": "#855432",  # oak pedestal highlight
        "s": "#4f5460",  # stone base rim
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "...............y................",
        "...........o....................",
        ".....................r..........",
        "................................",
        "........55555555555555555.......",
        ".....455444444444444444433......",
        "...454333333333333333333221.....",
        "..4322222222333333333222111.....",
        "....1111222333ror33322111.......",
        "........22333rooyr3221..........",
        ".........233rooyyr3211..........",
        ".........2333royr32211..........",
        ".........233rooyr3211...........",
        "........33222ror22111...........",
        ".......433222222221111..........",
        "......43221111111111111.........",
        "......kkkkkkkkkkkkkkkkk.........",
        ".......cbbbbbbaaaaaaa...........",
        ".......cbbcbbaabaaaas...........",
        ".......cbbcbbaabaaass...........",
        "......4cbcbbaaabaaas31..........",
        ".....43cbcbbaaabaaas211.........",
        ".....322222222222222111.........",
        "....______________________......",
        ".....____________________.......",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #11: BUNKER SHIELD (Item + Deployable Barricade)
# Reinforced riveted tower-pavise shield with weathered oak plates, burnished
# brass cross-brace & boss, and forged iron ground-anchor spikes.
# ----------------------------------------------------------------------------
register_sprite(
    slug="bunker_shield",
    title="Bunker Shield",
    category="Gods & Systems",
    role="Tower Pavise Item & Deployable Barricade",
    grounding="standing",
    dcss_context="camelot",
    palette={
        "1": "#242a33",  # riveted steel rim shadow
        "2": "#444e5e",  # steel rim dark
        "3": "#707d91",  # steel rim mid
        "4": "#a8b6cc",  # steel highlight / rivets
        "5": "#dbe6f7",  # specular steel glint
        "a": "#2e180c",  # heavy oak deep shadow
        "b": "#4d2a14",  # oak mid-shadow
        "c": "#703f1e",  # oak midtone
        "d": "#94572c",  # oak sunlit edge
        "g": "#6b450d",  # brass cross-brace shadow
        "G": "#a8741a",  # brass midtone
        "y": "#d9ae3c",  # brass highlight
        "Y": "#f7e088",  # boss glint
    },
    grid=[
        "................................",
        "................................",
        "................................",
        ".........454333333221...........",
        ".......454322222222211..........",
        "......44324333333324211.........",
        "......432dcccgGGgbbba21.........",
        "......432dccbgGGgbbba21.........",
        "......432dccbgGyGbbba21.........",
        "......432dc4bgGyGba4a21.........",
        "......432dccbgGyGbbba21.........",
        "......432ggggGGyGGggg21.........",
        "......432GGGGGYYYGGGG21.........",
        "......432GyGyGY5YGyGg21.........",
        "......432GGGGGYYYGGGG21.........",
        "......432ggggGGyGGggg21.........",
        "......332dccbgGyGbbba21.........",
        "......332dc4bgGyGba4a21.........",
        "......332dccbgGyGbbba21.........",
        "......332dccbgGGgbbba21.........",
        "......332cbbbgGGgbbaa21.........",
        "......3324bbbggggba4a21.........",
        "......32222222222222211.........",
        "......32142222222224111.........",
        ".......211111111111111..........",
        "........321.......211...........",
        "........431.......321...........",
        "........321.......211...........",
        ".........2.........1............",
        "......___________________.......",
        "......._________________........",
        "................................",
    ],
)

# ============================================================================
# 14 BESPOKE FROGCRAWL v0.2 32x32 PIXEL-ART SPRITES (DCSS 0.35.0 STYLE)
# ============================================================================

# ----------------------------------------------------------------------------
# #12: FROST RUNE (Snow Castle Rune)
# Jagged crystalline frost sigil — asymmetric glacial ice-star with razor
# icicle barbs, cool arctic facets, and a glowing cyan Norse frost glyph.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_frost",
    title="Frost Rune",
    category="v0.2 Branch: Snow Castle",
    role="Snow Castle Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="snow_castle",
    palette={
        "1": "#142a47",  # deep glacier navy shadow
        "2": "#264f78",  # arctic ice dark facet
        "3": "#4a87b8",  # frost blue midtone
        "4": "#88c6eb",  # glacial cyan highlight
        "5": "#d0f0ff",  # crisp ice rim
        "w": "#ffffff",  # snow / glyph specular glint
        "d": "#0f1b33",  # deep frost recess
        "c": "#38d9f5",  # glowing frost-glyph outer
        "C": "#aff7ff",  # glowing frost-glyph bright
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "...............w................",
        "..............542...............",
        "..............542...............",
        "......5.......532.......4.......",
        "......54....w54321.....32.......",
        ".......543.54332211..4321.......",
        "........543432dCdd223321........",
        ".........4332dcwcd22211.........",
        ".......54332dCcdCcd22111........",
        ".....544322ddCcwCcd222111.......",
        "....543322dddcCwCddd221111......",
        ".....43222dCccwwCccCd22111......",
        "......3222dddcCwCddd2211........",
        ".....43222ddCcwCcd2222111.......",
        "....432222dCcdCcd22211111.......",
        "......32222dcwcd2222111.........",
        "........3222ddCdd22111..........",
        ".......432.22222111..211........",
        "......432...222211....211.......",
        "......32.....2211......1........",
        "..............211...............",
        "..............21................",
        "...............1................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #13: HOARD RUNE (Lonely Mountain Rune)
# Crowned golden dragon-hoard rune — ornate octagonal burnished-gold dwarven
# medallion topped with a 3-point king's crown, radiant Arkenstone jewel,
# and blazing molten-gold/ruby hoard sigil in a dark bronze recess.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_hoard",
    title="Hoard Rune",
    category="v0.2 Branch: Lonely Mountain",
    role="Lonely Mountain Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="lonely_mountain",
    palette={
        "1": "#42250b",  # deep bronze shadow
        "2": "#7a4a12",  # antique gold dark
        "3": "#bf801d",  # burnished gold mid
        "4": "#edb936",  # bright royal gold
        "5": "#fff099",  # gold specular glint
        "d": "#1c130e",  # dark bronze recess
        "b": "#332218",  # recess inner bevel
        "r": "#9c1e26",  # hoard ruby shadow
        "R": "#eb4444",  # hoard ruby bright
        "a": "#73e2ff",  # Arkenstone cyan sheen
        "w": "#f7ffff",  # Arkenstone pure glint
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "...............5................",
        ".........54...453...43..........",
        ".........432.44w43.321..........",
        "..........4324a5a3221...........",
        "..........44334433221...........",
        "........54433222222111..........",
        ".......54332dbbbbbd2111.........",
        "......5432dbbd454dbb2111........",
        "......432dbbd45R54dbb211........",
        ".....4432dbd45RrR54db2111.......",
        ".....432dbbd43R5R34dbb211.......",
        ".....432dbbdd4rRr4ddbb211.......",
        ".....432dbbd45R5R54dbb211.......",
        ".....332dbbd43r5r34dbb211.......",
        ".....322dbd43dd4dd34db211.......",
        "......32dbbdd43534ddbb21........",
        "......322dbbd43434dbb211........",
        ".......322dbbb343bbb211.........",
        "........3222ddbbbdd211..........",
        ".........322222222111...........",
        "...........32222211.............",
        ".............2211...............",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #14: WYRM RUNE (Dragon's Lair Rune)
# Volcanic multi-hued wyrm-fang rune — jagged basalt crest framed by twin
# curved ivory dragon fangs, cradling multi-hued elemental scale gems
# (emerald, sapphire, amethyst) around a molten magma wyrm sigil.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_wyrm",
    title="Wyrm Rune",
    category="v0.2 Branch: Dragon's Lair",
    role="Dragon's Lair Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="dragons_lair",
    palette={
        "1": "#1c1621",  # basalt shadow
        "2": "#362c3d",  # volcanic dark slate
        "3": "#574a61",  # basalt midtone
        "4": "#82748f",  # basalt bevel highlight
        "i": "#9c8f7a",  # ivory fang shadow
        "I": "#d4cab4",  # ivory fang mid
        "w": "#f7f2e4",  # ivory fang bright tip
        "r": "#991f0f",  # molten lava dark
        "o": "#eb5c1a",  # volcanic flame orange
        "y": "#ffc845",  # magma core yellow
        "Y": "#fff4b8",  # white-hot magma glint
        "e": "#3dd16b",  # emerald dragon scale jewel
        "s": "#4296f5",  # sapphire dragon scale jewel
        "v": "#b362f5",  # amethyst dragon scale jewel
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "...............4................",
        "........w.....432.....I.........",
        ".......wI....4ee32....Ii........",
        "......wII...43ee221...IIi.......",
        "......wIi..432roy221..iIi.......",
        ".....wIIi.432roYyr211.iIIi......",
        ".....wIik4ssroYyyor211kiIi......",
        ".....wIik4ssroYoyorss1kiIi......",
        "......Iik322rroYorrss1kiI.......",
        "......Iik322roYYyor221kiI.......",
        "......iIk32roYyyYyor21kIi.......",
        ".......iIk2roYyryYor2kIi........",
        "........iIk2roYoyor2kIi.........",
        "........iIk2vvoYovv2kIi.........",
        ".........ik32vvovv21ki..........",
        ".........ik322ror221ki..........",
        "..........k3222r2221k...........",
        "...........322111211............",
        "............321..21.............",
        "............21....1.............",
        ".............1..................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #15: SUNKEN RUNE (Numenor / Atlantis Rune)
# Sea-jade trident & abyssal wave rune — curling verdigris/aquamarine wave
# crest sweeping around a sharp sunken-gold & seafoam Atlantean trident sigil.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_sunken",
    title="Sunken Rune",
    category="v0.2 Branch: Numenor / Atlantis",
    role="Numenor / Atlantis Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="sunken_atlantis",
    palette={
        "1": "#0c2030",  # abyssal indigo shadow
        "2": "#164054",  # deep sea-teal
        "3": "#226e75",  # sea-jade dark
        "4": "#3aad9e",  # sea-jade midtone
        "5": "#75decb",  # bright aquamarine
        "f": "#d9fff5",  # seafoam crest glint
        "g": "#735318",  # sunken gold shadow
        "G": "#c2932f",  # sunken gold mid
        "y": "#f2d46b",  # sunken gold bright
        "w": "#f5fcff",  # pearl glint
        "b": "#2b73a3",  # abyssal wave blue
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "...............w................",
        "..........y...5y4...y...........",
        ".........yG...4y3...Gg..........",
        "........f5y3..4y3..3G21.........",
        ".......f54y2b.4y3.b2G111........",
        "......f543y2bb4y3bb2G111........",
        ".....f5432yGyyGGGyyGG1111.......",
        ".....5432b22GyGGGyG22b111.......",
        ".....432bb2222yGy2222b211.......",
        "....f542b22211gGg1122b211.......",
        "....f54322f543gGg345f2b11.......",
        "....5432f5432bgGgb2345211.......",
        ".....4354322b1gGg1b223451.......",
        ".....f5432bb11gGg11bb2341.......",
        "......54322111gGg1112232........",
        ".......4322211gGg112221.........",
        "........3222222g222211..........",
        ".........322222g22211...........",
        "...........32222211.............",
        ".............2211...............",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #16: ELDRITCH RUNE (R'lyeh Rune)
# Eerie non-Euclidean teal-violet star-eye rune — bold twisted 5-pointed
# cyclopean stone pentacle cradling a staring violet-magenta slit-eye.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_eldritch",
    title="Eldritch Rune",
    category="v0.2 Branch: R'lyeh",
    role="R'lyeh Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="rlyeh",
    palette={
        "1": "#0f2420",  # cyclopean stone deep
        "2": "#1d473e",  # sunken R'lyeh stone
        "3": "#347a69",  # eerie sea-teal mid
        "4": "#5cb59b",  # wet teal highlight
        "5": "#a2e8cd",  # sickly jade glint
        "v": "#381554",  # eldritch violet deep
        "V": "#7730ad",  # eldritch violet mid
        "m": "#bd52e3",  # eldritch magenta glow
        "p": "#f0a3ff",  # bright eldritch rim
        "w": "#fff5ff",  # star-eye glint
        "y": "#f2ca3c",  # alien gold iris
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "...............5................",
        "..............542...............",
        ".............54321..............",
        ".............43221..............",
        "....54......432V211......4......",
        "....5433...432vVv211...432......",
        ".....54332432vVmVv21123321......",
        "......433222vVmpVvv222211.......",
        ".......4322vVmpypmVv2211........",
        "........32vVmpykypmVv21.........",
        ".......432vVmpwkyVmVv211........",
        ".......432vVmpykypmVv211........",
        ".......3222vVmpypmVv2111........",
        "......432222vVmpVvv22111........",
        ".....43222mv2vVmVv2vm2111.......",
        "....432221v..2vVv2..v12211......",
        "....43221....32V21....1221......",
        "...4321.....321.211....121......",
        "...321......21...11.....11......",
        "...21....................1......",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #17: OLYMPIAN RUNE (Mount Olympus Rune)
# Gilded marble lightning-laurel rune — sculpted marble tablet framed by
# distinct notched golden laurel fronds, cleaved diagonally by a blazing
# gold-white & electric-cyan Olympian thunderbolt.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_olympian",
    title="Olympian Rune",
    category="v0.2 Branch: Mount Olympus",
    role="Mount Olympus Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="olympus",
    palette={
        "1": "#545261",  # marble deep shadow
        "2": "#8b8799",  # marble midtone
        "3": "#c9c5d6",  # marble highlight
        "4": "#f2eff7",  # marble bright bevel
        "g": "#66450d",  # laurel bronze shadow
        "G": "#b5821c",  # laurel gold mid
        "y": "#edb936",  # laurel gold bright
        "Y": "#fff19e",  # laurel/bolt gold glint
        "s": "#163054",  # olympian sky recess
        "S": "#2b5b96",  # storm sky mid
        "c": "#59d8ff",  # lightning cyan halo
        "w": "#ffffff",  # pure thunderbolt core
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "..................wc............",
        "..........4433322wYc............",
        "......yG.4433222wYc1.Gg.........",
        ".....yG..432sSSwYcS2..Gg........",
        ".....yG.432sSSwYcSS21.Gg........",
        "....yG..432sSwYcSS211..Gg.......",
        "....yG.432sSwYwwYcw211.Gg.......",
        "....yG.432sScYwwwwYc21.Gg.......",
        "....yG.432sSScwYcwS211.Gg.......",
        "....G..332sSSwYcSS211..gG.......",
        "....gG.322sSwYcSSS211.Gg........",
        ".....G.322swYcSSS2211.Gg........",
        ".....gG.32wYcSSS2211.Gg.........",
        "......gG.wYc2sss211.Gg..........",
        ".......gGwY22222111Gg...........",
        "........cwgG22221GGg............",
        "..........gGGyGyGGg.............",
        "............gGGGGg..............",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #18: AESIR RUNE (Asgard Rune)
# Bifrost-runed iron valknut rune — three cleanly interlocking hammered-iron
# Norse triangles with silver bevels, braided with a bold radiant Bifrost
# rainbow arc glowing right through the central iron knot.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_aesir",
    title="Aesir Rune",
    category="v0.2 Branch: Asgard",
    role="Asgard Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="asgard",
    palette={
        "1": "#1d222e",  # forged iron deep
        "2": "#3e485e",  # iron dark mid
        "3": "#7383a3",  # hammered steel mid
        "4": "#b2c3e0",  # steel edge highlight
        "5": "#ebf2ff",  # steel glint
        "r": "#e84343",  # bifrost crimson
        "o": "#fa982f",  # bifrost amber
        "y": "#ffe657",  # bifrost gold
        "g": "#47d97b",  # bifrost emerald
        "c": "#42d4f5",  # bifrost cyan
        "v": "#a866f5",  # bifrost violet
        "w": "#ffffff",  # bifrost core glint
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "...............5................",
        "..............432...............",
        ".............43221..............",
        "............432.211.............",
        "...........432...211............",
        "..........432.5...211...........",
        "......5..432.432...211..4.......",
        ".....432432.4rr21...211432......",
        "....432k32.4rooy11...2k3221.....",
        "...432.k2.4ooygg211..k2.2111....",
        "..432..43rroygwwc211432..2111...",
        "..432243rooyggccvv2c221122111...",
        "...3223222yyggccvv2221112111....",
        "....22222111kccvk1111111111.....",
        "........432..4v2..211...........",
        ".......432...432...211..........",
        "......432....321....211.........",
        ".....4322222232122222211........",
        "......32222222112222211.........",
        ".............211................",
        "..............1.................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #19: PHARAONIC RUNE (Pyramidal Mound Rune)
# Obsidian & gold solar scarab rune — broad winged Egyptian scarab carved in
# glossy obsidian & hammered pharaonic gold, lifting a blazing solar disk
# with wide lapis & turquoise inlaid scarab wings.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_pharaonic",
    title="Pharaonic Rune",
    category="v0.2 Branch: Pyramidal Mound",
    role="Pyramidal Mound Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="pyramidal_mound",
    palette={
        "1": "#14121c",  # obsidian shadow
        "2": "#2a263b",  # obsidian mid
        "3": "#524c70",  # obsidian sheen
        "4": "#8880ab",  # obsidian highlight
        "g": "#73460c",  # pharaoh gold dark
        "G": "#bd7d17",  # pharaoh gold mid
        "y": "#f2c138",  # royal gold bright
        "Y": "#fff2a1",  # gold glint
        "b": "#173673",  # lapis shadow
        "B": "#2e67c9",  # lapis inlay
        "t": "#42c7bd",  # turquoise inlay
        "o": "#eb6d1a",  # solar rim orange
        "w": "#fff8d6",  # blazing sun disk core
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "..............Yo................",
        ".............YwYo...............",
        ".............YwwY...............",
        "..............oYo...............",
        ".........yG...yGy...Gg..........",
        ".........G4433222111Gg..........",
        ".....yyG.g4322yGy221g.Ggg.......",
        "....yBBGy.4322yYy221.gBBGg......",
        "...yBttBGy321gGYGg11gBttBGg.....",
        "...yBBBBGy431gGYGg11gBBBBGg.....",
        "....yGGGyy432gGyGg21gGGGGg......",
        ".....yGyy.432gGyGg21.ggGg.......",
        "......yG..432gGyGg21..Gg........",
        ".......yG.332gGyGg21.Gg.........",
        "........g.322gGyGg21.g..........",
        ".........G322gGyGg21g...........",
        "........yG221gGyGg11Gg..........",
        "........G.2211gGg111.g..........",
        "...........2211g111.............",
        "............y2111g..............",
        ".............gGGg...............",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #20: DEVIC RUNE (Mount Meru Rune)
# Radiant lotus-vajra storm rune — symmetrical golden double-pronged Vedic
# thunder-vajra rising from a crimson-saffron lotus blossom, crackling with
# sapphire-cyan divine storm arcs.
# ----------------------------------------------------------------------------
register_sprite(
    slug="rune_devic",
    title="Devic Rune",
    category="v0.2 Branch: Mount Meru",
    role="Mount Meru Rune of Zot",
    release="v0.2",
    grounding="centered",
    dcss_context="mount_meru",
    palette={
        "r": "#6b1428",  # lotus deep crimson
        "R": "#b52b48",  # lotus rose mid
        "p": "#eb6777",  # lotus saffron-pink
        "P": "#fcb5ac",  # lotus petal glint
        "g": "#6e440d",  # vajra brass shadow
        "G": "#c2821b",  # vajra gold mid
        "y": "#f5c43d",  # radiant vajra gold
        "Y": "#fff5b8",  # gold glint
        "b": "#1a2e66",  # storm indigo
        "B": "#3870cf",  # storm sapphire
        "c": "#6be0ff",  # storm lightning cyan
        "w": "#ffffff",  # divine white core
    },
    grid=[
        "................................",
        "................................",
        "................................",
        "................................",
        "...............w................",
        "..........cc..Yyc..cc...........",
        ".........cYyc.yGg.cyGc..........",
        ".........cyGcByGGBcGgc..........",
        "..........yGccyGwBcGg...........",
        "...........yGcyGwBGg............",
        "............yGGwGGg.............",
        "........c....yGwGg....c.........",
        ".......Yyc..YyyGgg..cyG.........",
        "......yGccYyyGwGggyGcGg.........",
        "......yGwYyyGwwGwGyywGg.........",
        ".......yGcyyGGwGGyycGg..........",
        "........c..PpyGwGpRc............",
        ".........PppPyGyGpRRr...........",
        ".......PppPRpyGyGpRRRr..........",
        "......PppRRpRyGyGRpRRrr.........",
        "......ppRRrPpyGyGpRrRRr.........",
        ".......RRrr.pyGyGp.rRr..........",
        "........rr.cryGyGrc.r...........",
        "...........cyyGGggc.............",
        "............c.yg.c..............",
        "..............g.................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #21: SMAUG THE GOLDEN (Lonely Mountain Boss)
# Colossal burnished-gold & ember wyrm — regal crowned golden dragon facing
# 3/4-left with sweeping horned skull, blazing molten-ember throat & chest
# armor studded with a gleaming Arkenstone glint, huge fiery-bronze wings.
# ----------------------------------------------------------------------------
register_sprite(
    slug="smaug",
    title="Smaug the Golden",
    category="v0.2 Boss: Lonely Mountain",
    role="Lonely Mountain Final Boss",
    release="v0.2",
    grounding="standing",
    dcss_context="lonely_mountain",
    palette={
        "1": "#472406",  # deep bronze shadow
        "2": "#874e0f",  # aged gold shadow
        "3": "#cf8a1b",  # burnished gold mid
        "4": "#f2c238",  # bright gold scale
        "5": "#fff2a1",  # gold specular glint
        "m": "#3d1b0c",  # wing membrane dark
        "M": "#7a3615",  # wing membrane mid
        "n": "#b55821",  # wing membrane fiery amber
        "r": "#a61c0c",  # furnace ember dark
        "o": "#f25b14",  # furnace glow orange
        "y": "#ffcb38",  # furnace core yellow
        "e": "#ff2442",  # blazing ruby dragon eye
        "w": "#f5ecd9",  # ivory fangs & claws
        "j": "#66f2de",  # diamond/Arkenstone belly jewel glint
    },
    grid=[
        "................................",
        "................................",
        ".........5........55..54.4......",
        "........54...55..54nn4nn4n3.....",
        ".....5..43..54nn.4nMnMMnMn21....",
        "....544.43254nMM4k4MMmMMmM211...",
        "..55432443214nMm3k4nMmkmMm2111..",
        "..54e54322113MM2k43Mmk2mM2111...",
        "..443221111k2m1k432m2k22111.....",
        "..kwowk1111k11k443221111........",
        "...koyk2211k1k454yo3211.........",
        "....k23321kk4543yoo3211.........",
        ".....454221k44oyor32211.........",
        "....5443211k43oyjyor32211.......",
        "...54321..k433oyoor322111....5..",
        "..4421....k43oyoor3322111...54..",
        "..ww1.....k433or333221111..543..",
        "..........453322333221111.5432..",
        ".........443322233222111144321..",
        "........4332k2233322211144321...",
        ".......4321.k333221111143321....",
        ".......321..k33212211143321.....",
        "......4321...3211221133221......",
        "......3211...22112212221........",
        ".....4321....321.2211...........",
        ".....3211....321.3211...........",
        "....43211...4321.3211...........",
        "...ww211...ww211.ww11...........",
        "...________________________.....",
        "....______________________......",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #22: GREAT CTHULHU (R'lyeh Boss)
# Winged octopoid sunken-teal eldritch titan — bulbous sea-jade cephalopod
# brow, blazing crimson-amber slit eyes, curling sucker-lined tentacle beard,
# dark tattered bat-dragon wings, muscular sunken-teal torso & webbed claws.
# ----------------------------------------------------------------------------
register_sprite(
    slug="cthulhu",
    title="Great Cthulhu",
    category="v0.2 Boss: R'lyeh",
    role="R'lyeh Final Boss",
    release="v0.2",
    grounding="standing",
    dcss_context="rlyeh",
    palette={
        "1": "#0d2120",  # abyssal black-teal shadow
        "2": "#1c4540",  # deep sunken teal
        "3": "#327567",  # eldritch teal midtone
        "4": "#58a68f",  # sea-green highlight
        "5": "#91d9be",  # slimy wet specular
        "w": "#18242e",  # tattered wing membrane dark
        "W": "#2d4354",  # wing membrane mid
        "r": "#577d87",  # wing bone rib
        "s": "#94baa2",  # pale tentacle sucker
        "e": "#f02c4d",  # eldritch eye crimson
        "y": "#ffc65c",  # eldritch eye amber core
        "v": "#a65ce6",  # cosmic violet glint
        "c": "#c8d6c5",  # webbed claws
    },
    grid=[
        "................................",
        "................................",
        ".............5543...............",
        ".....r......554321......r.......",
        "....rWr....45432211....rWr......",
        "...rWWWr..4432v22111..rWWWr.....",
        "..rWWwWWrk4e4k22k4e1krWwWWWr....",
        "..rWwwWWrk3y2k22k2y1krWwwWWr....",
        "..rWwwWWk544322222111kWWwwWr....",
        "..rWwwWkk43s42s22s421kkWwwWr....",
        "...rWwWk44323s23s22211kWwWr.....",
        "...rWwWk432k32s2s2k211kWwWr.....",
        "....rWWk43k422s2s22k21kWWr......",
        ".....rkk43k2s2422s2k21kkr.......",
        ".....54432k2s2322s2k2211........",
        "....44321.k42k32k22k.2211.......",
        "...43211..k31k32k12k..2111......",
        "...3211...432k22k221...211......",
        "...c21....4322222211....21c.....",
        "....c.....4322v22211.....c......",
        "..........4322222211............",
        "..........3322112211............",
        "..........4321..2211............",
        ".........4321....2211...........",
        ".........3211....2111...........",
        "........4321......2111..........",
        "........3211......2111..........",
        ".......cc21........11cc.........",
        "......____________________......",
        ".......__________________.......",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #23: OBERON, KING OF AMBER (Throne of Chaos F1 Boss)
# Regal amber-armored royal sovereign wielding the glowing Pattern blade —
# broad gleaming burnished-amber & obsidian royal plate, horned Amber crown,
# sweeping forest-emerald cloak, Pattern-sigil buckler on left, and angled
# iridescent cyan-silver Pattern Greatsword held high on right.
# ----------------------------------------------------------------------------
register_sprite(
    slug="oberon",
    title="Oberon, King of Amber",
    category="v0.2 Boss: Throne of Chaos",
    role="Throne of Chaos Floor 1 Boss",
    release="v0.2",
    grounding="standing",
    dcss_context="throne_of_chaos",
    palette={
        "1": "#1d1a26",  # obsidian armor shadow
        "2": "#3e374f",  # smoked iron plate
        "3": "#756a8c",  # smoked plate highlight
        "a": "#7a400a",  # dark amber plate shadow
        "A": "#c77416",  # burnished amber mid
        "y": "#f5ad2a",  # bright amber gold
        "Y": "#ffe885",  # royal amber specular
        "e": "#0e3824",  # emerald royal cloak dark
        "E": "#216b45",  # emerald royal cloak mid
        "g": "#42a36e",  # emerald cloak highlight
        "f": "#d4a483",  # noble sovereign skin
        "b": "#736b68",  # iron-grey royal beard
        "s": "#829bb8",  # Pattern blade steel
        "c": "#52e8ff",  # Pattern rune cyan glow
        "w": "#ffffff",  # Pattern blade pure glint
    },
    grid=[
        "................................",
        "................................",
        "...........Y..Y..Y..........w...",
        "...........yAyAyAy.........cw...",
        "...........aAAAAAa........sw....",
        "...........yY32211.......cw.....",
        "..........y3kfkfk11.....sw......",
        "..........22kfffk11....cw.......",
        "...........2kbbbk1....sw........",
        "......gEEYYyAAaAAyY22cw.........",
        ".....gEEyYAy2AAA2yA1swEEg.......",
        "....gEEyYA22yAYAy21cw2EEg.......",
        "...gEEyY2k1k2yAy2kYAAYEEg.......",
        "...gEEy2kcck2AAA2k.Ay2EEg.......",
        "...eEE2kcwckAAYAA..aA2EEe.......",
        "...eEE2kcck32yAy21..k2EEe.......",
        "...eEE21kk.32aAa21...EEe........",
        "...eEE1....32AAA21...EEe........",
        "...eEE.....32aAa21...EEe........",
        "...eEE.....321kk11...EEe........",
        "...eEE.....yA2..A1...EEe........",
        "...eEE.....yA2..A1...EEe........",
        "...eEE.....321..21...EEe........",
        "...eEE.....321..21...EEe........",
        "...eEE.....yA1..A1...EEe........",
        "...eee.....321..21...eee........",
        "..........yA21..A11.............",
        ".........32211..2111............",
        "........________________........",
        ".........______________.........",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #24: THE SERPENT OF CHAOS (Throne of Chaos F2 Ultimate Boss)
# Coiled prismatic obsidian & chaos-flame cosmic serpent — massive towering
# S-coiled obsidian great serpent filling the tile, open fanged jaws
# crackling with cosmic fire, and bold prismatic chaos-flame dorsal crest
# & glowing energy fissures (crimson, gold, emerald, cyan, violet).
# ----------------------------------------------------------------------------
register_sprite(
    slug="serpent_of_chaos",
    title="The Serpent of Chaos",
    category="v0.2 Boss: Throne of Chaos",
    role="Throne of Chaos Final Boss",
    release="v0.2",
    grounding="standing",
    dcss_context="throne_of_chaos",
    palette={
        "1": "#161121",  # void obsidian deep
        "2": "#2e2442",  # obsidian scale dark
        "3": "#524273",  # obsidian scale mid
        "4": "#8570ad",  # obsidian ridge highlight
        "5": "#c8bce0",  # scale specular glint
        "r": "#e62952",  # chaos flame crimson
        "o": "#fa8224",  # chaos flame orange
        "y": "#ffe65c",  # chaos flame gold
        "g": "#3ee087",  # chaos emerald vein
        "c": "#4ae8ff",  # chaos cyan arc
        "v": "#b559ff",  # chaos violet spine
        "w": "#ffffff",  # cosmic star-white core
        "f": "#f2eadb",  # ivory fangs
    },
    grid=[
        "................................",
        "................................",
        "..........vv.rr.yy..............",
        "........vv45543211o.............",
        "......cc4543222111rr............",
        ".....4543yw4322111vv............",
        "....44322222211111c.............",
        "...432221111122111cc............",
        "...kfwfk111.4543211gg...........",
        "....kck221.454cc3211yy..........",
        ".....kk321.432gg22111oo.........",
        ".......4324432yy221111rr........",
        "........324322oo221111vv........",
        "........44322rr2221111c.........",
        ".......45322vv22211111cc........",
        "......45422cc2222111111.........",
        ".....45432gg22222111111..vv.....",
        "....45432yy2k454322111145432....",
        "...45432oo2k454cc322114543211...",
        "...4432rr2k4432gg22214432211....",
        "...432vv2k4322yy22211432211.....",
        "...322cc2k322oo22211132211......",
        "....32222k32rr22221112211.......",
        ".....433222vv2222111111.........",
        "....454322cc22222111111.........",
        "....44322ggyyoorrvv21111........",
        "....3222222222222221111.........",
        "....322111111111111111..........",
        "...______________________.......",
        "....____________________........",
        "................................",
        "................................",
    ],
)

# ----------------------------------------------------------------------------
# #25: ZEUS (Mount Olympus Boss)
# Storm-crowned white-bearded thunder god in gilded marble chiton wielding
# the jagged crackling Skybreaker thunderbolt — heroic broad shoulders, deep
# royal storm-indigo mantle contrasting cleanly on marble, flowing white
# beard, golden laurel storm-crown, and zig-zag cyan-gold lightning spear.
# ----------------------------------------------------------------------------
register_sprite(
    slug="zeus",
    title="Zeus",
    category="v0.2 Boss: Mount Olympus",
    role="Mount Olympus Final Boss",
    release="v0.2",
    grounding="standing",
    dcss_context="olympus",
    palette={
        "s": "#8c5d3e",  # god skin shadow
        "S": "#c78d65",  # god skin mid
        "f": "#ebb891",  # god skin sunlit highlight
        "1": "#545163",  # marble chiton deep shadow
        "2": "#8d8a9e",  # marble chiton mid
        "3": "#cfccd9",  # marble chiton bright
        "4": "#f5f4fa",  # marble white specular
        "b": "#11284d",  # deep storm mantle shadow
        "B": "#224d8f",  # royal storm mantle mid
        "u": "#4782d1",  # storm mantle highlight
        "g": "#784d0c",  # gold trim shadow
        "G": "#cc901f",  # gold trim mid
        "y": "#f5cf4c",  # gold laurel / bolt highlight
        "h": "#8f9bb0",  # white hair/beard shadow
        "c": "#47dcff",  # Skybreaker lightning cyan
        "w": "#fff8b8",  # Skybreaker white-gold core
    },
    grid=[
        "................................",
        "................................",
        "...........y..y..y.........cw...",
        "..........yGyGyGyG........cwy...",
        ".........4h44444h1.......cwyc...",
        ".........4hfSfSfh1......cwy.....",
        ".........h4ffff4h1.....cwyc.....",
        "..........44hh441......cwyc.....",
        "......uBBu4444hhgG.....wycwy....",
        ".....uBBBu4344hGGyfS..cwycwy....",
        "....uBBBu4332G211fSfScwyc.......",
        "....uBBB4332G2111SSfwyc.........",
        "...uBBBu432G21112SScwy..........",
        "...bBBB432G2111221.wyc..........",
        "...bBBB33G21112211cwy...........",
        "...bBBB3gGyGyGyGg1yc............",
        "...bBBB43322221111..............",
        "...bBBB43322221111..............",
        "...bBBB33222221111..............",
        "...bBBB33222121111..............",
        "...bBBB32222121111..............",
        "...bBBB32221121111..............",
        "...bBBB32221121111..............",
        "...bBBBgGGGGGGGGg1..............",
        "...bBBB33221122111..............",
        "...bbbb.fS1..1Ss................",
        "........fS1..1Ss................",
        ".......gGG1..1GGg...............",
        "....._______________............",
        "......_____________.............",
        "................................",
        "................................",
    ],
)

assert len(SPRITES) == 25, f"Expected 25 sprites (11 v0.1 + 14 v0.2), got {len(SPRITES)}"


def compute_sprite_stats(rgba):
    """Return technical QA metrics for a 32x32 RGBA buffer."""
    opaque_colors = set()
    semi_outside_shadow = 0
    min_x, min_y, max_x, max_y = 32, 32, -1, -1
    opaque_count = 0
    for y in range(TILE_SIZE):
        for x in range(TILE_SIZE):
            off = (y * TILE_SIZE + x) * 4
            r, g, b, a = rgba[off : off + 4]
            if a >= 240:
                opaque_count += 1
                opaque_colors.add((r, g, b))
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
            elif a > 0 and y < 25:
                semi_outside_shadow += 1
    return {
        "opaque_pixels": opaque_count,
        "unique_opaque_colors": len(opaque_colors),
        "semi_alpha_outside_shadow": semi_outside_shadow,
        "bbox": [min_x, min_y, max_x, max_y],
    }


def main():
    ap = argparse.ArgumentParser(
        description="Generate 25 bespoke FrogCrawl v0.1+v0.2 32x32 CC0 sprites + manifest.json."
    )
    ap.add_argument(
        "--out-dir",
        default=os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "lib",
            "xtra",
            "dcss32",
            "frogcrawl",
        ),
    )
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    entries = []
    for slug, (pal, grid) in SPRITES.items():
        rgba = render_grid(grid, pal, auto_outline=True)
        png = encode_rgba_png(TILE_SIZE, TILE_SIZE, rgba)
        out_path = os.path.join(args.out_dir, f"{slug}.png")
        with open(out_path, "wb") as f:
            f.write(png)

        stats = compute_sprite_stats(rgba)
        meta = dict(SPRITE_META[slug])
        meta["sha256"] = hashlib.sha256(png).hexdigest()
        meta["bytes"] = len(png)
        meta["dimensions"] = [TILE_SIZE, TILE_SIZE]
        meta["qa_metrics"] = stats
        entries.append(meta)

    manifest = {
        "project": "FrogCrawl",
        "version": "v0.2",
        "spec": "docs/design/frogcrawl_content_and_branches.md",
        "generator": "scripts/generate_frogcrawl_sprites.py",
        "license": "CC0-1.0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "tile_size": TILE_SIZE,
        "house_style": "DCSS 0.35.0 32x32 RGBA (hard binary alpha, 1px #0a080e outline, 45deg top-left lighting)",
        "tier2_bespoke_count": len(entries),
        "tier2_v01_count": sum(1 for e in entries if e["release"] == "v0.1"),
        "tier2_v02_count": sum(1 for e in entries if e["release"] == "v0.2"),
        "tier1_shared_custom_sprites": [
            {
                "slug": "beholder",
                "source": "lib/xtra/dcss32/custom/beholder.png",
                "role": "Playable Beholder Species (v0.1)",
                "license": "CC0-1.0",
            },
            {
                "slug": "mirror_crystal",
                "source": "lib/xtra/dcss32/custom/mirror_crystal.png",
                "role": "Mirror-Master Background & Crystal Castle Floor Mirrors (v0.1)",
                "license": "CC0-1.0",
            },
        ],
        "sprites": entries,
    }

    manifest_path = os.path.join(args.out_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")

    print(
        f"[frogcrawl-sprites] Generated {len(entries)} 32x32 CC0 PNGs + manifest.json in {args.out_dir}"
    )


if __name__ == "__main__":
    main()
