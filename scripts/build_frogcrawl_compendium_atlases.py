#!/usr/bin/env python3
"""
Build real CC0 32x32 sprite atlases for the FrogCrawl Compendium on crawlband.org:
  - site/assets/tiles/atlas_frogcrawl_dngn.png  (atlas ID 6: 41 distinct biome floor+wall pairs)
  - site/assets/tiles/atlas_frogcrawl_mons.png  (atlas ID 7: all 682 FrogCrawl + DCSS 0.35 monsters)

Reads authentic CC0 32x32 sprites (read-only) from a local FrogCrawl checkout
(default: /home/mgarland/Work/frogcrawl/crawl-ref/source) and updates:
  - site/data/frogcrawl/branches.json
  - site/data/frogcrawl/monsters.json

Requires ImageMagick (`magick`) and PyYAML (`yaml`).
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FC_SRC = Path("/home/mgarland/Work/frogcrawl/crawl-ref/source")
DEFAULT_UNKNOWN_MD = REPO_ROOT / "scripts/TILES_UNDER_UNKNOWN_LICENSE.md"

ATLAS_DNGN_ID = 6
ATLAS_MONS_ID = 7
ATLAS_MISC_ID = 8
DNGN_COLS = 16
MONS_COLS = 32
MISC_COLS = 32

UNKNOWN_LICENSE_FILES: set[str] = set()


def load_unknown_license_set(md_path: Path) -> set[str]:
    if not md_path.is_file():
        raise FileNotFoundError(f"Missing CC0 audit exclusion list: {md_path}")
    out: set[str] = set()
    for raw in md_path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s.startswith("- "):
            out.add(s[2:].strip())
    return out


def is_cc0_safe(png_path: Path, rltiles: Path) -> bool:
    if not png_path.exists():
        return False
    rel = png_path.relative_to(rltiles).as_posix()
    if "UNUSED" in rel.split("/"):
        return False
    if png_path.name in UNKNOWN_LICENSE_FILES:
        return False
    return True


def assert_cc0_safe(png_path: Path, rltiles: Path) -> None:
    if not is_cc0_safe(png_path, rltiles):
        raise RuntimeError(f"CC0 license gate rejected non-CC0 or UNUSED tile: {png_path}")

# 41 unique, authentic DCSS 0.35.0 biome floor + wall PNG pairs (relative to rltiles/)
BRANCH_BIOME_TILES: Dict[str, Tuple[str, str]] = {
    # Core Spine (7)
    "BRANCH_DUNGEON":        ("dngn/floor/rect_gray0.png",            "dngn/wall/brick_gray0.png"),
    "BRANCH_TEMPLE":         ("dngn/floor/marble_floor1.png",         "dngn/wall/shrine_stone_wall0.png"),
    "BRANCH_LAIR":           ("dngn/floor/lair0.png",                 "dngn/wall/lair0.png"),
    "BRANCH_ORC":            ("dngn/floor/orc0.png",                  "dngn/wall/orc0.png"),
    "BRANCH_VAULTS":         ("dngn/floor/limestone0.png",            "dngn/wall/vault0.png"),
    "BRANCH_DEPTHS":         ("dngn/floor/depthstone_floor0.png",     "dngn/wall/wall_stone_depths0.png"),
    "BRANCH_ZOT":            ("dngn/floor/zot_diamonds0.png",         "dngn/wall/zot_blue0.png"),

    # Frog Branches (19 in v0.2.0 — all 6 Tiers + Throne of Chaos)
    "BRANCH_CAMELOT":         ("dngn/floor/white_marble0.png",         "dngn/wall/marble_wall1.png"),
    "BRANCH_WITCH_WOOD":      ("dngn/floor/floor_vines0.png",          "dngn/wall/brick_brown-vines0.png"),
    "BRANCH_CRYSTAL_CASTLE":  ("dngn/floor/crystal_floor0.png",        "dngn/wall/crystal_wall_cyan.png"),
    "BRANCH_ICKY_CAVE":       ("dngn/floor/bog_green0.png",            "dngn/wall/slime_stone0.png"),
    "BRANCH_TIDAL_CAVE":      ("dngn/floor/grey_dirt0.png",            "dngn/wall/wall_stone_shoals0.png"),
    "BRANCH_TROLL_CAVE":      ("dngn/floor/dirt0.png",                 "dngn/wall/stone2_brown0.png"),
    "BRANCH_SNOW_CASTLE":     ("dngn/floor/ice0.png",                  "dngn/wall/rime_wall0.png"),
    "BRANCH_LONELY_MOUNTAIN": ("dngn/floor/seismorock0.png",           "dngn/wall/stone_wall_scorched0.png"),
    "BRANCH_ANTI_MAGIC_CAVE": ("dngn/floor/mesh0.png",                 "dngn/wall/lab-metal0.png"),
    "BRANCH_DARK_CAVE":       ("dngn/floor/mystic_chasm0.png",         "dngn/wall/wall_hall_shadows0.png"),
    "BRANCH_DRAGONS_LAIR":    ("dngn/floor/lava00.png",                "dngn/wall/wall_stone_pyre0.png"),
    "BRANCH_FROG_PORTAL":     ("dngn/floor/sprouting_ruin00.png",      "dngn/wall/wall_vines0.png"),
    "BRANCH_NUMENOR":         ("dngn/floor/moss0.png",                 "dngn/wall/emerald1.png"),
    "BRANCH_RLYEH":           ("dngn/floor/necro_squares00.png",       "dngn/wall/wall_baleful0.png"),
    "BRANCH_OLYMPUS":         ("dngn/floor/marble_floor2.png",         "dngn/wall/church0.png"),
    "BRANCH_ASGARD":          ("dngn/floor/metal_silver0.png",         "dngn/wall/icy_stone0.png"),
    "BRANCH_PYRAMIDAL_MOUND": ("dngn/floor/sandstone_floor1.png",      "dngn/wall/relief_brown0.png"),
    "BRANCH_MOUNT_MERU":      ("dngn/floor/crystal0.png",              "dngn/wall/crystal_wall_lightblue.png"),
    "BRANCH_THRONE_OF_CHAOS": ("dngn/floor/blade_floor0.png",          "dngn/wall/wall_clear_permarock_chaos0.png"),

    # Major DCSS Branches (16)
    "BRANCH_ELF":            ("dngn/floor/mosaic0.png",               "dngn/wall/elf-stone0.png"),
    "BRANCH_SWAMP":          ("dngn/floor/swamp0.png",                "dngn/wall/stone_mossy0.png"),
    "BRANCH_SHOALS":         ("dngn/floor/sand1.png",                 "dngn/wall/shoals_wall1.png"),
    "BRANCH_SNAKE":          ("dngn/floor/snake-a0.png",              "dngn/wall/snake0.png"),
    "BRANCH_SPIDER":         ("dngn/floor/spider00.png",              "dngn/wall/spider00.png"),
    "BRANCH_SLIME":          ("dngn/floor/acidic_floor0.png",         "dngn/wall/slime0.png"),
    "BRANCH_CRYPT":          ("dngn/floor/crypt0.png",                "dngn/wall/crypt0.png"),
    "BRANCH_TOMB":           ("dngn/floor/tomb0.png",                 "dngn/wall/tomb0.png"),
    "BRANCH_ABYSS":          ("dngn/floor/floor_nerves0.png",         "dngn/wall/wall_stone_abyss_a0.png"),
    "BRANCH_PANDEMONIUM":    ("dngn/floor/demonic_red1.png",          "dngn/wall/wall_stone_pan0.png"),
    "BRANCH_VESTIBULE":      ("dngn/floor/infernal01.png",            "dngn/wall/hell01.png"),
    "BRANCH_DIS":            ("dngn/floor/iron0.png",                 "dngn/wall/metal_wall.png"),
    "BRANCH_GEHENNA":        ("dngn/floor/rough_red0.png",            "dngn/wall/permarock_red0.png"),
    "BRANCH_COCYTUS":        ("dngn/floor/frozen0.png",               "dngn/wall/ice_wall0.png"),
    "BRANCH_TARTARUS":       ("dngn/floor/black_cobalt01.png",        "dngn/wall/cobalt_stone01.png"),
    "BRANCH_ZIGGURAT":       ("dngn/floor/swirlstone0.png",           "dngn/wall/vaults-crystal0.png"),

    # Timed Portals & Bonus Vaults (11)
    "BRANCH_SEWER":          ("dngn/floor/mud0.png",                  "dngn/wall/wall_oozing0.png"),
    "BRANCH_OSSUARY":        ("dngn/floor/green_bones01.png",         "dngn/wall/wall_stone_ossuary0.png"),
    "BRANCH_BAILEY":         ("dngn/floor/pebble_brown0.png",         "dngn/wall/brick_brown0.png"),
    "BRANCH_VOLCANO":        ("dngn/floor/volcanic_floor0.png",       "dngn/wall/volcanic_wall0.png"),
    "BRANCH_ICE_CAVE":       ("dngn/floor/icy_floor0.png",            "dngn/wall/ice_block0.png"),
    "BRANCH_GAUNTLET":       ("dngn/floor/gauntlet0.png",             "dngn/wall/stone_black_marked0.png"),
    "BRANCH_BAZAAR":         ("dngn/floor/metal_gold0.png",           "dngn/wall/tukima_marble_wall0.png"),
    "BRANCH_TROVE":          ("dngn/floor/runelight0.png",            "dngn/wall/crystal_wall_yellow.png"),
    "BRANCH_DESOLATION":     ("dngn/floor/endless_salt0.png",         "dngn/wall/desolation1.png"),
    "BRANCH_GULCH":          ("dngn/floor/floor_gulch0.png",          "dngn/wall/wall_stone_gulch0.png"),
    "BRANCH_WIZLAB":         ("dngn/floor/studio0.png",               "dngn/wall/crystal_bookcase0.png"),

    # God Pockets (4)
    "BRANCH_ARENA":          ("dngn/floor/sandstone_floor0.png",      "dngn/wall/sandstone_wall0.png"),
    "BRANCH_XOM_ARENA":      ("dngn/floor/etched0.png",               "dngn/wall/metal_wall_xom_a0.png"),
    "BRANCH_CRUCIBLE":       ("dngn/floor/cobble_blood1.png",         "dngn/wall/crucible_of_flesh0.png"),
    "BRANCH_NECROPOLIS":     ("dngn/floor/necropolis_squares_1.png",  "dngn/wall/wall_stone_necropolis_1.png"),
}

# Clean taxonomy, naming, attachment metadata, and hints for every FrogCrawl branch/portal/god pocket.
# Preserves accurate engine fields while fixing portal/god-pocket attachment & eliminating duplicate "Arena" confusion.
BRANCH_META: Dict[str, Dict[str, object]] = {
    # --- Category 0: Core Spine ---
    "BRANCH_DUNGEON": {
        "category": "Core Spine",
        "category_order": 0,
        "parent": "Start",
        "rec_xl": "XL 1-14",
        "hint": "Condensed 12-floor main Dungeon spine leading to Temple, Lair, Orc, Camelot, Vaults, and Depths.",
    },
    "BRANCH_TEMPLE": {
        "category": "Core Spine",
        "category_order": 0,
        "parent": "Dungeon:4-7",
        "rec_xl": "XL 5-8",
        "hint": "Sanctuary of altars where you choose your patron deity (or smash an altar under the Altar Smashing rule).",
    },
    "BRANCH_LAIR": {
        "category": "Core Spine",
        "category_order": 0,
        "parent": "Dungeon:7-9",
        "rec_xl": "XL 10-14",
        "hint": "Condensed 4-floor Lair of Beasts; hub to your S-branches (Swamp, Shoals, Snake, Spider, Witch-Wood) and Slime.",
    },
    "BRANCH_ORC": {
        "category": "Core Spine",
        "category_order": 0,
        "parent": "Dungeon:8-10",
        "rec_xl": "XL 10-14",
        "hint": "2-floor Orcish Mines packed with shops, orc priests/sorcerers, and the entrance to the Elven Halls.",
    },
    "BRANCH_VAULTS": {
        "category": "Core Spine",
        "category_order": 0,
        "parent": "Dungeon:11-12",
        "rec_xl": "XL 17-23",
        "hint": "4-floor iron-and-limestone fortress (1-rune gate). Vaults:4 holds the Silver Rune behind its infamous warden ambush.",
    },
    "BRANCH_DEPTHS": {
        "category": "Core Spine",
        "category_order": 0,
        "parent": "Dungeon:12",
        "rec_xl": "XL 19-25",
        "hint": "4-floor endgame threshold connecting to Crystal Castle, Hell, Abyss, Pandemonium, Ziggurats, and the Realm of Zot.",
    },
    "BRANCH_ZOT": {
        "category": "Core Spine",
        "category_order": 0,
        "parent": "Depths:4 (3 Runes)",
        "rec_xl": "XL 24-27",
        "hint": "5-floor draconian citadel housing the Orb of Zot behind Orbs of Fire, ancient liches, and killer klowns.",
        "reward": "Orb of Zot (Ascension)",
    },

    # --- Category 1: Frog Branches ---
    "BRANCH_CAMELOT": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Dungeon:10-12",
        "rec_xl": "XL 11-16",
        "hint": "3-floor FrogComposband chivalric citadel featuring Round Table knights, Arthur Pendragon, and an interactive Reforge Anvil.",
        "reward": "Reforge Anvil + Knightly Arsenal",
    },
    "BRANCH_WITCH_WOOD": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Lair:2-4",
        "rec_xl": "XL 13-18",
        "hint": "4-floor overgrown Lair S-branch haunted by boggarts, briar curses, Gertrude, and Shelob guarding the Bramble Rune.",
        "reward": "Bramble Rune of Zot",
    },
    "BRANCH_CRYSTAL_CASTLE": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Depths:1-2",
        "rec_xl": "XL 18-25",
        "tier": "Tier 4 · Vaults & Depths",
        "tier_key": "depths",
        "hint": "3-floor prismatic citadel of reflective crystal halls guarded by The Diamond Dragon and the Crystal Rune.",
        "reward": "Crystal Rune of Zot",
    },
    "BRANCH_ICKY_CAVE": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Dungeon:5-8",
        "rec_xl": "XL 6-10",
        "tier": "Tier 1 · Early & Spine",
        "tier_key": "spine",
        "hint": "2-floor corrosive ooze and acid-mold cavern ruled by The Icky Queen, yielding an Alchemy & Evocables trove.",
        "reward": "Alchemy & Evocables Trove",
    },
    "BRANCH_TIDAL_CAVE": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Dungeon:5-8",
        "rec_xl": "XL 7-11",
        "tier": "Tier 1 · Early & Spine",
        "tier_key": "spine",
        "hint": "3-floor flooded sea-cave of shifting causeways and shallow/deep water ruled by Grendel.",
        "reward": "Jewelry & Potion Grotto",
    },
    "BRANCH_TROLL_CAVE": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Dungeon:9-12",
        "rec_xl": "XL 11-15",
        "tier": "Tier 2 · Mid Dungeon",
        "tier_key": "mid",
        "hint": "3-floor rubble-choked troll warren pairing with Camelot; defeat Spulga, the Troll Priestess for Armourer Shops & a Reforge Anvil.",
        "reward": "Reforge Anvil + Armourer Shops",
    },
    "BRANCH_SNOW_CASTLE": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Lair:2-4",
        "rec_xl": "XL 13-18",
        "tier": "Tier 3 · Lair & S-Branches",
        "tier_key": "lair",
        "hint": "4-floor open glacial fortress ruled by the giant illusionist Utgard-Loke guarding the Frost Rune of Zot.",
        "reward": "Frost Rune of Zot",
    },
    "BRANCH_LONELY_MOUNTAIN": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Lair:2-4",
        "rec_xl": "XL 14-19",
        "tier": "Tier 3 · Lair & S-Branches",
        "tier_key": "lair",
        "hint": "4-floor volcanic treasure cavern of drakes and gold hoards ruled by Smaug the Golden guarding the Hoard Rune and Arkenstone of Thrain.",
        "reward": "Hoard Rune + Arkenstone of Thrain",
    },
    "BRANCH_ANTI_MAGIC_CAVE": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Vaults:2-3",
        "rec_xl": "XL 18-23",
        "tier": "Tier 4 · Vaults & Depths",
        "tier_key": "depths",
        "hint": "3-floor iron foundry pulsing with antimagic dampening that rewards martial, ranged, and Pakellas builds; defeat Golem Forgemaster.",
        "reward": "Golem Set Wing + Reforge Anvil",
    },
    "BRANCH_DARK_CAVE": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Depths:2-3",
        "rec_xl": "XL 20-25",
        "tier": "Tier 4 · Vaults & Depths",
        "tier_key": "depths",
        "hint": "3-floor pitch-black ambush labyrinth shrinking LOS to 4 tiles; confront Null, the Living Void.",
        "reward": "Shadowstalker Set Wing",
    },
    "BRANCH_DRAGONS_LAIR": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Depths:3-4",
        "rec_xl": "XL 22-27",
        "tier": "Tier 4 · Vaults & Depths",
        "tier_key": "depths",
        "hint": "4-floor lava-ringed wyrm caldera offering an alternate 3rd-rune gauntlet ruled by Ancalagon the Black.",
        "reward": "Wyrm Rune + Multi-Hued Dragon Scales",
    },
    "BRANCH_FROG_PORTAL": {
        "name": "Frog Portals (7 Vaults)",
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Timed Portals (D:3-Depths)",
        "rec_xl": "XL 5-25",
        "tier": "Portal · Frog Timed",
        "tier_key": "portal",
        "hint": "7 iconic FrogComposband 1-floor timed portals: Warrens (Mughash), Hideout (Meng Huo), Chameleon Cave, Eyrie (Thorondor), Old Castle, Battlefield (Khamul), and Parody-mode Disaster Area (Godzilla).",
        "reward": "Acquirement, Reforge Anvil & Boss Loot",
    },
    "BRANCH_NUMENOR": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Zot:1",
        "rec_xl": "XL 25-27",
        "tier": "Tier 5 · Extended & Pantheons",
        "tier_key": "extended",
        "hint": "3-floor submerged Atlantean temple beneath Zot:1 ruled by the world-serpent Jormungand guarding the Sunken Rune.",
        "reward": "Sunken Rune of Zot",
    },
    "BRANCH_RLYEH": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Zot:2-3",
        "rec_xl": "XL 26-27",
        "tier": "Tier 5 · Extended & Pantheons",
        "tier_key": "extended",
        "hint": "4-floor non-Euclidean abyss of Mutagenic Fog, Doom horrors, Purified Mutation Catalysts, and Great Cthulhu.",
        "reward": "Eldritch Rune + Purified Mutation Catalyst",
    },
    "BRANCH_OLYMPUS": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Depths:4 (Pantheon)",
        "rec_xl": "XL 25-27",
        "tier": "Tier 5 · Extended & Pantheons",
        "tier_key": "extended",
        "hint": "3-floor storm-crowned marble Pantheon ruled by Zeus, King of Olympus, guarding the Olympian Rune & Olympian Set capstone.",
        "reward": "Olympian Rune + Olympian Set",
    },
    "BRANCH_ASGARD": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Depths:4 (Pantheon)",
        "rec_xl": "XL 25-27",
        "tier": "Tier 5 · Extended & Pantheons",
        "tier_key": "extended",
        "hint": "3-floor Bifrost & frost-iron Pantheon ruled by Odin, the Allfather, guarding the Aesir Rune.",
        "reward": "Aesir Rune of Zot",
    },
    "BRANCH_PYRAMIDAL_MOUND": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Depths:4 (Pantheon)",
        "rec_xl": "XL 25-27",
        "tier": "Tier 5 · Extended & Pantheons",
        "tier_key": "extended",
        "hint": "3-floor solar sandstone Pantheon ruled by Amun, the Sun Sovereign, guarding the Pharaonic Rune & Archmage Set capstone.",
        "reward": "Pharaonic Rune + Archmage Set",
    },
    "BRANCH_MOUNT_MERU": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Depths:4 (Pantheon)",
        "rec_xl": "XL 25-27",
        "tier": "Tier 5 · Extended & Pantheons",
        "tier_key": "extended",
        "hint": "3-floor celestial sky-temple Pantheon ruled by Indra, Lord of Storms, guarding the Devic Rune.",
        "reward": "Devic Rune of Zot",
    },
    "BRANCH_THRONE_OF_CHAOS": {
        "category": "Frog Branch",
        "category_order": 1,
        "parent": "Zot:5 Chaos Gate (Orb or 5+ Runes)",
        "rec_xl": "XL 27 (Post-Zot)",
        "tier": "Tier 6 · Post-Zot Finale",
        "tier_key": "chaos",
        "hint": "2-floor ultimate Post-Zot endgame: defeat Oberon on Floor 1 and The Serpent of Chaos on Floor 2 to earn the Chaos Ascended (Serpent Slayer) crown.",
        "reward": "Chaos Ascended (Serpent Slayer) Crown",
    },

    # --- Category 2: Major DCSS Branches ---
    "BRANCH_ELF": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Orc:2",
        "rec_xl": "XL 14-18",
        "hint": "3-floor arcane stronghold of deep elf casters. High willpower and resists recommended before raiding Elf:3's Hall of Blades & Vault.",
        "reward": "Elf:3 High-Tier Loot Vault",
    },
    "BRANCH_SWAMP": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Lair:2-3",
        "rec_xl": "XL 13-18",
        "hint": "4-floor flooded bog of hydras, swamp dragons, and spriggans guarding the Decaying Rune.",
    },
    "BRANCH_SHOALS": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Lair:2-3",
        "rec_xl": "XL 13-18",
        "hint": "4-floor tidal archipelago of merfolk, sirens, and krakens guarding the Barnacled Rune.",
    },
    "BRANCH_SNAKE": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Lair:2-3",
        "rec_xl": "XL 13-18",
        "hint": "4-floor naga and serpent sanctuary demanding poison resistance to claim the Serpentine Rune.",
    },
    "BRANCH_SPIDER": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Lair:2-3",
        "rec_xl": "XL 13-18",
        "hint": "4-floor claustrophobic web warren of fast venomous arachnids and orb spiders guarding the Gossamer Rune.",
    },
    "BRANCH_SLIME": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Lair:3-4",
        "rec_xl": "XL 16-22",
        "hint": "5-floor corrosive cavern ruled by The Royal Jelly. No floor loot until you conquer Slime:5's treasure chamber.",
    },
    "BRANCH_CRYPT": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Vaults:2-3",
        "rec_xl": "XL 18-23",
        "hint": "3-floor necromantic catacomb of liches, curse skulls, and tormentors leading down to the Tomb.",
    },
    "BRANCH_TOMB": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Crypt:3",
        "rec_xl": "XL 25-27",
        "hint": "3-floor apex extended challenge of royal mummies, death curses, and forced ambushes guarding the Golden Rune.",
    },
    "BRANCH_ABYSS": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Depths:3-4 / Banishment",
        "rec_xl": "XL 20-27",
        "hint": "Ever-shifting chaotic expanse of mutators and spatial rifts; search Abyss:3+ for the Abyssal Rune.",
    },
    "BRANCH_PANDEMONIUM": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Depths:3-4",
        "rec_xl": "XL 24-27",
        "hint": "Infinite demonic realms holding 4 unique Pan Lords (Mnoleg, Lom Lobon, Cerebov, Gloorx Vloq) plus the Demonic Rune.",
    },
    "BRANCH_VESTIBULE": {
        "name": "Vestibule of Hell",
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Depths:3-4",
        "rec_xl": "XL 25-27",
        "hint": "Gateway to the four Hells (Dis, Gehenna, Cocytus, Tartarus), guarded by Geryon and his hell-beasts.",
    },
    "BRANCH_DIS": {
        "name": "Iron City of Dis",
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Vestibule:1",
        "rec_xl": "XL 26-27",
        "hint": "7-floor iron fortress of hell sentinels, iron giants, and corrosive Hell effects ruled by Dispater.",
    },
    "BRANCH_GEHENNA": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Vestibule:1",
        "rec_xl": "XL 26-27",
        "hint": "7-floor fiery obsidian inferno of brimstone fiends and hellions ruled by Asmodeus.",
    },
    "BRANCH_COCYTUS": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Vestibule:1",
        "rec_xl": "XL 26-27",
        "hint": "7-floor frozen wasteland of ice fiends, shard shrikes, and chilling Hell effects ruled by Antaeus.",
    },
    "BRANCH_TARTARUS": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Vestibule:1",
        "rec_xl": "XL 26-27",
        "hint": "7-floor shadow-cursed pit of tzitzimimeh and silence-casting undead ruled by Ereshkigal.",
    },
    "BRANCH_ZIGGURAT": {
        "category": "DCSS Branch",
        "category_order": 2,
        "parent": "Depths:1-4 / Pan",
        "rec_xl": "XL 27",
        "hint": "27-floor escalating arena gauntlet for max-power characters seeking mega-loot and bragging rights.",
        "reward": "Massive Artifact & Consumable Hoard",
    },

    # --- Category 3: Timed Portals & Bonus Vaults ---
    "BRANCH_SEWER": {
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (D:3-6)",
        "rec_xl": "XL 4-8",
        "tier": "Portal · Early Timed",
        "tier_key": "portal",
        "hint": "Early timed portal draining into damp tunnels of adders, bullfrogs, and Purgy; solid early consumables & gear.",
        "reward": "Early Consumables & Gear Cache",
    },
    "BRANCH_OSSUARY": {
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (D:4-8)",
        "rec_xl": "XL 6-10",
        "tier": "Portal · Early Timed",
        "tier_key": "portal",
        "hint": "Early timed tomb of mummies, skeletons, and sarcophagi with a risk-reward relic cache at the end.",
        "reward": "Early Weapons, Armour & Scrolls",
    },
    "BRANCH_BAILEY": {
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (D:9-12 / Orc)",
        "rec_xl": "XL 11-15",
        "tier": "Portal · Mid Timed",
        "tier_key": "portal",
        "hint": "Fortified orcish and gnollish keep accessed via timed portal; rich in enchanted weapons and armour.",
        "reward": "Fortress Armoury & Scrolls",
    },
    "BRANCH_VOLCANO": {
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (D:10-12 / Lair)",
        "rec_xl": "XL 12-16",
        "tier": "Portal · Mid Timed",
        "tier_key": "portal",
        "hint": "Timed volcanic fissure teeming with salamanders, hell hounds, and lava rivers; bring rF+.",
        "reward": "Fire-Themed Artifacts & Gems",
    },
    "BRANCH_ICE_CAVE": {
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (D:10-12 / Lair)",
        "rec_xl": "XL 12-16",
        "tier": "Portal · Mid Timed",
        "tier_key": "portal",
        "hint": "Timed glacial cavern inhabited by ice beasts, simulacra, and frost giants; bring rC+.",
        "reward": "Frost-Themed Artifacts & Books",
    },
    "BRANCH_GAUNTLET": {
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Portal Vault (Lair / D:11-12)",
        "rec_xl": "XL 13-17",
        "tier": "Portal · Mid Timed",
        "tier_key": "portal",
        "hint": "Branching series of one-way combat arenas culminating in a Minotaur guarding your chosen reward path.",
        "reward": "Player-Chosen Loot Path",
    },
    "BRANCH_BAZAAR": {
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (D:6-Vaults)",
        "rec_xl": "Any XL (Gold)",
        "tier": "Portal · Merchant",
        "tier_key": "portal",
        "hint": "Extraplanar merchant market packed with rare shops; bring gold before the portal collapses.",
        "reward": "High-End Specialty Shops",
    },
    "BRANCH_TROVE": {
        "name": "Treasure Trove",
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Toll Portal (D:10-Depths)",
        "rec_xl": "Toll Entry",
        "tier": "Portal · Vault",
        "tier_key": "portal",
        "hint": "Sealed treasure room demanding a specific toll (gold, potions, scrolls, or a rune) in exchange for a massive item haul.",
        "reward": "High-Density Treasure Room",
    },
    "BRANCH_DESOLATION": {
        "name": "Desolation of Salt",
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (Vaults / Depths)",
        "rec_xl": "XL 17-22",
        "tier": "Portal · Late Timed",
        "tier_key": "portal",
        "hint": "Blinding salt desert of saltlings, peacekeepers, and imperial myrmidons guarding dense endgame loot.",
        "reward": "Late-Game Artifact Vault",
    },
    "BRANCH_GULCH": {
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (Vaults / Depths)",
        "rec_xl": "XL 17-22",
        "tier": "Portal · Late Timed",
        "tier_key": "portal",
        "hint": "DCSS 0.35 toxic chasm filled with junkyard constructs and corrosive hazards around a high-value cache.",
        "reward": "Late-Game Forged Loot Cache",
    },
    "BRANCH_WIZLAB": {
        "name": "Wizard's Laboratory",
        "category": "Timed Portal",
        "category_order": 3,
        "parent": "Timed Portal (Depths / Vaults)",
        "rec_xl": "XL 19-25",
        "tier": "Portal · Late Timed",
        "tier_key": "portal",
        "hint": "Bespoke arcane workshop of a legendary wizard (Cigotuvi, Iskenderun, Zonguldrok, etc.) with thematic mechanics and treasure.",
        "reward": "Signature Spellbooks & Artifacts",
    },

    # --- Category 4: God Pockets ---
    "BRANCH_ARENA": {
        "name": "Okawaru's Arena",
        "category": "God Pocket",
        "category_order": 4,
        "parent": "God Pocket · Okawaru Duel",
        "rec_xl": "XL 12-22",
        "tier": "God Pocket · Okawaru",
        "tier_key": "god",
        "hint": "Okawaru's 1v1 Duel pocket arena — pulls a single chosen foe out of the main dungeon for an honorable fight to the death.",
        "reward": "Isolated 1v1 Duel + Piety",
    },
    "BRANCH_XOM_ARENA": {
        "name": "Xom's Funhouse Arena",
        "category": "God Pocket",
        "category_order": 4,
        "parent": "God Pocket · Xom Chaos",
        "rec_xl": "Any XL",
        "tier": "God Pocket · Xom",
        "tier_key": "god",
        "hint": "DCSS 0.35 Xom's Chaotic Funhouse Arena — Xom whisks his toy into a bizarre spectacle arena for his own amusement.",
        "reward": "Xom's Whimsical Chaos Gifts",
    },
    "BRANCH_CRUCIBLE": {
        "name": "Crucible of Flesh",
        "category": "God Pocket",
        "category_order": 4,
        "parent": "God Pocket · Makhleb",
        "rec_xl": "XL 10-18",
        "tier": "God Pocket · Makhleb",
        "tier_key": "god",
        "hint": "Makhleb's blood-soaked pocket trial where apostates and initiates face waves of lesser and greater demons.",
        "reward": "Makhleb Penance / Mark Trial",
    },
    "BRANCH_NECROPOLIS": {
        "name": "Necropolis",
        "category": "God Pocket",
        "category_order": 4,
        "parent": "God Pocket · Yredelemnul",
        "rec_xl": "XL 12-20",
        "tier": "God Pocket · Yredelemnul",
        "tier_key": "god",
        "hint": "Yredelemnul's shadowy undead pocket realm brimming with black-torch-lit tombs and bound souls.",
        "reward": "Bound Souls & Undead Spoils",
    },
}

# Explicit CC0 mappings for composite/draconian/tentacle/item-based monsters and v0.2 bespoke bosses
EXPLICIT_MONSTER_PNGS: Dict[str, str] = {
    "dancing weapon":             "item/weapon/long_sword1.png",
    "draconian":                  "mon/draco/draco-base-brown.png",
    "black draconian":            "mon/draco/draco-base-black.png",
    "green draconian":            "mon/draco/draco-base-green.png",
    "grey draconian":             "mon/draco/draco-base-grey.png",
    "pale draconian":             "mon/draco/draco-base-pale.png",
    "purple draconian":           "mon/draco/draco-base-purple.png",
    "red draconian":              "mon/draco/draco-base-red.png",
    "white draconian":            "mon/draco/draco-base-white.png",
    "yellow draconian":           "mon/draco/draco-base-yellow.png",
    "draugr":                     "mon/undead/draugr/draugr_humanoid_medium.png",
    "haunted armour":             "item/armour/crystal_plate.png",
    "kraken":                     "mon/aquatic/kraken_head.png",
    "mannequin":                  "mon/nonliving/mannequins/mannequin_elf.png",
    "mutant beast":               "mon/mutantbeast/base3.png",
    "simulacrum":                 "mon/undead/simulacra/simulacrum_small.png",
    "zombie":                     "mon/undead/zombies/zombie_human.png",
    "tentacle":                   "mon/tentacles/kraken_ends/kraken_tentacle1.png",
    "tentacle segment":           "mon/tentacles/kraken_segments/kraken_tentacle_segment_E_N.png",
    "eldritch tentacle":          "mon/tentacles/eldritch_ends/eldritch_tentacle1.png",
    "eldritch tentacle segment":  "mon/tentacles/eldritch_segments/eldritch_tentacle_segment_E_N.png",
    "snaplasher vine":            "mon/tentacles/vine_ends/vine_N.png",
    "snaplasher vine segment":    "mon/tentacles/vine_segments/vine_segment_E_N.png",
    "starspawn tentacle":         "mon/tentacles/starspawn_ends/starspawn_tentacle_N.png",
    "starspawn tentacle segment": "mon/tentacles/starspawn_segments/starspawn_tentacle_segment_E_N.png",
    # Bespoke FrogCrawl v0.1 & v0.2 CC0 bosses
    "arthur pendragon":           "frogcrawl/arthur_pendragon.png",
    "shelob":                     "frogcrawl/shelob.png",
    "the diamond dragon":         "frogcrawl/diamond_dragon.png",
    "smaug the golden":           "frogcrawl/smaug.png",
    "great cthulhu":              "frogcrawl/cthulhu.png",
    "oberon":                     "frogcrawl/oberon.png",
    "the serpent of chaos":       "frogcrawl/serpent_of_chaos.png",
    "zeus":                       "frogcrawl/zeus.png",
    "godzilla":                   "frogcrawl/godzilla.png",
    "jormungand":                 "mon/animals/sea_snake.png",
    # Bespoke FrogCrawl v0.3 CC0 prestige bosses & Mirror-Master construct
    "arcane mirror":              "frogcrawl/mirror_crystal.png",
    "lucifer the father of lies": "mon/unique/asmodeus.png",
    "metatron the voice of heaven": "mon/holy/seraph.png",
}


def parse_tile_txt(rltiles: Path, filename: str, out: Dict[str, Path]) -> None:
    p = rltiles / filename
    if not p.exists():
        return
    sdir = ""
    for raw in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("%sdir"):
            parts = line.split(None, 1)
            sdir = parts[1].strip() if len(parts) > 1 else ""
            continue
        if line.startswith("%"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            rel, sym = parts[0], parts[1]
            cand = (rltiles / sdir / f"{rel}.png") if sdir else (rltiles / f"{rel}.png")
            if not cand.exists():
                alt = rltiles / f"{rel}.png"
                if alt.exists():
                    cand = alt
            if sym not in out and is_cc0_safe(cand, rltiles):
                out[sym] = cand


def build_montage(png_paths: List[Path], cols: int, out_png: Path) -> Tuple[int, int]:
    """Pack PNG sprites into a crisp 32x32 grid atlas using ImageMagick."""
    rows = math.ceil(len(png_paths) / cols)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    # Use @file list so long command lines never overflow ARG_MAX
    list_file = out_png.with_suffix(".tilelist.txt")
    try:
        list_file.write_text("\n".join(str(p) for p in png_paths) + "\n", encoding="utf-8")
        cmd = [
            "magick", "montage",
            "-background", "none",
            "-gravity", "south",
            "-filter", "Point",
            "-tile", f"{cols}x{rows}",
            "-geometry", "32x32>+0+0",
            f"@{list_file}",
            "-strip",
            "-define", "png:compression-level=9",
            f"PNG32:{out_png}",
        ]
        subprocess.run(cmd, check=True)
    finally:
        if list_file.exists():
            list_file.unlink()

    dims = subprocess.check_output(
        ["magick", "identify", "-format", "%w %h", str(out_png)], text=True
    ).strip().split()
    return int(dims[0]), int(dims[1])


def sync_branches(rltiles: Path) -> None:
    branches_path = REPO_ROOT / "site/data/frogcrawl/branches.json"
    branches = json.loads(branches_path.read_text(encoding="utf-8"))

    tile_order: List[Path] = []
    tile_index: Dict[Path, Tuple[int, int]] = {}

    def register_tile(rel_path: str) -> Dict[str, object]:
        full = rltiles / rel_path
        assert_cc0_safe(full, rltiles)
        if full not in tile_index:
            idx = len(tile_order)
            tile_order.append(full)
            tile_index[full] = (idx % DNGN_COLS, idx // DNGN_COLS)
        c, r = tile_index[full]
        return {"a": ATLAS_DNGN_ID, "c": c, "r": r, "tint": "FFFFFF"}

    seen_pairs = set()
    for b in branches:
        enum = b.get("enum", "")
        if enum not in BRANCH_BIOME_TILES:
            raise KeyError(f"Branch {enum!r} ({b.get('name')}) missing from BRANCH_BIOME_TILES")
        fl_rel, wl_rel = BRANCH_BIOME_TILES[enum]
        b["floor_sprite"] = register_tile(fl_rel)
        b["wall_sprite"] = register_tile(wl_rel)
        pair_key = (
            b["floor_sprite"]["c"], b["floor_sprite"]["r"],
            b["wall_sprite"]["c"], b["wall_sprite"]["r"],
        )
        if pair_key in seen_pairs:
            raise ValueError(f"Duplicate floor+wall pair for {enum}")
        seen_pairs.add(pair_key)

        meta = BRANCH_META.get(enum, {})
        for k, v in meta.items():
            b[k] = v
        # Ensure defaults exist for any future v0.2 branch
        b.setdefault("category", "Frog Branch" if b.get("origin") == "FROG" else "DCSS Branch")
        b.setdefault("category_order", 1 if b.get("origin") == "FROG" else 2)

    # Sort: Core Spine -> Frog Branches -> Major DCSS Branches -> Timed Portals -> God Pockets
    branches.sort(key=lambda b: (b.get("category_order", 9), b.get("min_depth", 99), b.get("name", "")))

    atlas_out = REPO_ROOT / "site/assets/tiles/atlas_frogcrawl_dngn.png"
    w, h = build_montage(tile_order, DNGN_COLS, atlas_out)
    max_c, max_r = w // 32, h // 32
    for b in branches:
        for key in ("floor_sprite", "wall_sprite"):
            sp = b[key]
            assert 0 <= sp["c"] < max_c and 0 <= sp["r"] < max_r, f"OOB sprite in {b['name']}: {sp}"

    branches_path.write_text(json.dumps(branches, indent=2) + "\n", encoding="utf-8")
    size_kb = atlas_out.stat().st_size / 1024.0
    print(f"[branches] Packed {len(tile_order)} biome tiles -> {atlas_out.name} ({w}x{h}, {size_kb:.1f} KB); {len(branches)} branches updated ({len(seen_pairs)}/{len(branches)} unique pairs, 0 non-CC0).")


def sync_monsters(fc_src: Path, rltiles: Path) -> None:
    mons_path = REPO_ROOT / "site/data/frogcrawl/monsters.json"
    monsters = json.loads(mons_path.read_text(encoding="utf-8"))

    enum_to_png: Dict[str, Path] = {}
    for tf in ("dc-mon.txt", "dc-demon.txt", "dc-feat.txt", "dc-misc.txt"):
        parse_tile_txt(rltiles, tf, enum_to_png)

    # Parse dat/mons/*.yaml
    name_to_yaml: Dict[str, Dict[str, Optional[str]]] = {}
    for yp in sorted(glob.glob(str(fc_src / "dat/mons/*.yaml"))):
        d = yaml.safe_load(Path(yp).read_text(encoding="utf-8"))
        if not isinstance(d, dict) or not d.get("name"):
            continue
        base = Path(yp).stem
        name_to_yaml[str(d["name"]).lower()] = {
            "enum": str(d.get("enum") or base.replace("-", "_")),
            "tile": str(d["tile"]) if d.get("tile") else None,
            "species": str(d["species"]) if d.get("species") else None,
            "genus": str(d["genus"]) if d.get("genus") else None,
        }

    # Parse simple case returns from tilepick.cc
    tp_cases: Dict[str, str] = {}
    tilepick = fc_src / "tilepick.cc"
    if tilepick.exists():
        txt = tilepick.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(
            r"case\s+(MONS_[A-Z0-9_]+):(?:\s*case\s+MONS_[A-Z0-9_]+:)*\s*(?://[^\n]*\n\s*)*return\s+(TILEP_[A-Z0-9_]+)",
            txt,
        ):
            tp_cases[m.group(1)] = m.group(2).replace("TILEP_", "")

    tile_order: List[Path] = []
    tile_index: Dict[Path, Tuple[int, int]] = {}
    missing: List[str] = []

    for mon in monsters:
        nm = str(mon["name"]).lower()
        png: Optional[Path] = None

        if nm in EXPLICIT_MONSTER_PNGS:
            cand = rltiles / EXPLICIT_MONSTER_PNGS[nm]
            if is_cc0_safe(cand, rltiles):
                png = cand

        if png is None:
            yi = name_to_yaml.get(nm)
            if yi:
                cands: List[str] = []
                if yi["tile"]:
                    t = yi["tile"].upper()
                    cands.extend([f"MONS_{t}", t])
                en = (yi["enum"] or "").upper()
                cands.append(f"MONS_{en}")
                if f"MONS_{en}" in tp_cases:
                    cands.append(tp_cases[f"MONS_{en}"])
                if yi["species"]:
                    cands.append(f"MONS_{yi['species'].upper()}")
                if yi["genus"]:
                    cands.append(f"MONS_{yi['genus'].upper()}")
                for c in cands:
                    if c in enum_to_png:
                        png = enum_to_png[c]
                        break

        if png is None:
            missing.append(mon["name"])
            continue

        if png not in tile_index:
            idx = len(tile_order)
            tile_order.append(png)
            tile_index[png] = (idx % MONS_COLS, idx // MONS_COLS)

        c, r = tile_index[png]
        mon["sprite"] = {"a": ATLAS_MONS_ID, "c": c, "r": r, "tint": "FFFFFF"}

    if missing:
        raise RuntimeError(f"Unmatched FrogCrawl monsters ({len(missing)}): {missing[:20]}")

    error_pngs = [str(p) for p in tile_order if p.name == "error.png"]
    if error_pngs:
        raise RuntimeError(f"Fallback misc/error.png leaked into monster atlas: {error_pngs}")

    atlas_out = REPO_ROOT / "site/assets/tiles/atlas_frogcrawl_mons.png"
    w, h = build_montage(tile_order, MONS_COLS, atlas_out)
    max_c, max_r = w // 32, h // 32
    for mon in monsters:
        sp = mon["sprite"]
        assert 0 <= sp["c"] < max_c and 0 <= sp["r"] < max_r, f"OOB sprite in {mon['name']}: {sp}"

    mons_path.write_text(json.dumps(monsters, indent=2) + "\n", encoding="utf-8")
    size_kb = atlas_out.stat().st_size / 1024.0
    print(f"[monsters] Packed {len(tile_order)} unique monster sprites -> {atlas_out.name} ({w}x{h}, {size_kb:.1f} KB); {len(monsters)}/{len(monsters)} monsters matched.")


# 27 real DCSS 0.35.0 god altars (relative to rltiles/)
GOD_ALTAR_PNGS: Dict[str, str] = {
    "Zin":            "dngn/altars/zin1.png",
    "Shining One":    "dngn/altars/shining_one.png",
    "Kikubaaqudgha":  "dngn/altars/kikubaaqudgha.png",
    "Yredelemnul":    "dngn/altars/yredelemnul.png",
    "Xom":            "dngn/altars/xom0.png",
    "Vehumet":        "dngn/altars/vehumet1.png",
    "Okawaru":        "dngn/altars/okawaru.png",
    "Makhleb":        "dngn/altars/makhleb_flame1.png",
    "Sif Muna":       "dngn/altars/sif_muna1.png",
    "Trog":           "dngn/altars/trog.png",
    "Nemelex Xobeh":  "dngn/altars/nemelex1.png",
    "Elyvilon":       "dngn/altars/elyvilon.png",
    "Lugonu":         "dngn/altars/lugonu.png",
    "Beogh":          "dngn/altars/beogh.png",
    "Jiyva":          "dngn/altars/jiyva01.png",
    "Fedhas":         "dngn/altars/fedhas.png",
    "Cheibriados":    "dngn/altars/cheibriados.png",
    "Ashenzari":      "dngn/altars/ashenzari.png",
    "Dithmenos":      "dngn/altars/dithmenos1.png",
    "Gozag":          "dngn/altars/gozag0.png",
    "Qazlal":         "dngn/altars/qazlal0.png",
    "Ru":             "dngn/altars/ru.png",
    "Pakellas":       "dngn/altars/pakellas0.png",
    "Uskayaw":        "dngn/altars/uskayaw.png",
    "Hepliaklqana":   "dngn/altars/hep0.png",
    "Wu Jian":          "dngn/altars/wu_jian.png",
    "Ignis":            "dngn/altars/ignis.png",
    "Bahamut & Tiamat": "dngn/altars/ecumenical.png",
}

EXPLICIT_SPELL_PNGS: Dict[str, str] = {
    "SPELL_SONIC_WAVE":          "gui/spells/air/airstrike.png",
    "SPELL_UNLEASH_DESTRUCTION": "gui/invocations/makhleb_minor_destruction.png",
    "SPELL_HURL_TORCHLIGHT":     "gui/invocations/yred_hurl_torchlight.png",
    "SPELL_PLACE_MIRROR":        "frogcrawl/mirror_crystal.png",
}

SPECIES_PNGS: Dict[str, str] = {
    "SP_BARACHI":        "player/base/frog_m.png",
    "SP_BEHOLDER":       "frogcrawl/beholder.png",
    "SP_COGLIN":         "player/base/coglin.png",
    "SP_DEEP_ELF":       "player/base/deep_elf_f.png",
    "SP_DEMIGOD":        "player/base/demigod_m.png",
    "SP_DEMONSPAWN":     "player/base/demonspawn_red_m.png",
    "SP_DJINNI":         "player/base/djinni_red_m.png",
    "SP_BASE_DRACONIAN": "player/base/draconian.png",
    "SP_FROG_DRAGON":    "frogcrawl/dragon_hatchling.png",
    "SP_FAIRY":          "frogcrawl/fairy_player.png",
    "SP_FELID":          "player/felids/cat1.png",
    "SP_FORMICID":       "player/base/formicid.png",
    "SP_GALE_CENTAUR":   "player/base/gale_centaur_m.png",
    "SP_GARGOYLE":       "player/base/gargoyle_m.png",
    "SP_GNOLL":          "player/base/gnoll_m.png",
    "SP_GOBLIN":         "mon/humanoids/goblin.png",
    "SP_HUMAN":          "player/base/human_m.png",
    "SP_HYDRA":          "mon/dragons/hydra4.png",
    "SP_KOBOLD":         "player/base/kobold_m.png",
    "SP_MERFOLK":        "player/base/merfolk_f.png",
    "SP_MINOTAUR":       "player/base/minotaur_m.png",
    "SP_MOUNTAIN_DWARF": "player/base/dwarf_m.png",
    "SP_MUMMY":          "player/base/mummy_m.png",
    "SP_NAGA":           "player/base/naga_green_m.png",
    "SP_OCTOPODE":       "player/base/octopode1.png",
    "SP_ONI":            "player/base/oni_blue_m.png",
    "SP_POLTERGEIST":    "player/base/poltergeist.png",
    "SP_REVENANT":       "player/base/revenant.png",
    "SP_SPRIGGAN":       "player/base/spriggan_m.png",
    "SP_TENGU":          "player/base/tengu_winged_m.png",
    "SP_TROLL":           "player/base/troll_m.png",
    "SP_VINE_STALKER":    "player/base/vine_stalker_green_m.png",
    "SP_TWO_HEADED_OGRE": "mon/humanoids/two_headed_ogre.png",
    "SP_SILENT_SPECTRE":  "player/base/shadow.png",
    "SP_POSSESSOR":       "mon/undead/phantom.png",
}

PERSONALITY_PNGS: Dict[str, str] = {
    "Ordinary (Personality)": "item/armour/leather_armour1.png",
    "Mighty (Personality)":   "item/weapon/battle_axe1.png",
    "Shrewd (Personality)":   "item/book/cyan.png",
    "Hasty (Personality)":    "gui/abilities/blinkbolt.png",
    "Patient (Personality)":  "item/armour/shields/tower_shield1.png",
    "Sneaky (Personality)":   "item/weapon/athame1.png",
    "Pious (Personality)":    "dngn/altars/ecumenical.png",
    "Chaotic (Personality)":  "gui/abilities/wordofchaos.png",
    "Lucky (Personality)":    "dngn/altars/nemelex1.png",
    "Fragile (Personality)":  "frogcrawl/mirror_crystal.png",
}

BACKGROUND_PNGS: Dict[str, str] = {
    "JOB_AIR_ELEMENTALIST":   "gui/spells/air/shock.png",
    "JOB_ALCHEMIST":          "gui/spells/alchemy/mephitic_cloud.png",
    "JOB_ARTIFICER":          "item/wand/gem_gold.png",
    "JOB_BERSERKER":          "dngn/altars/trog.png",
    "JOB_BRIGAND":            "item/weapon/athame2.png",
    "JOB_CHAOS_KNIGHT":       "dngn/altars/xom0.png",
    "JOB_CINDER_ACOLYTE":     "dngn/altars/ignis.png",
    "JOB_CONJURER":           "gui/spells/conjuration/magic_dart.png",
    "JOB_DELVER":             "gui/abilities/shaft_self.png",
    "JOB_EARTH_ELEMENTALIST": "gui/spells/earth/sandblast.png",
    "JOB_ENCHANTER":          "item/book/copper.png",
    "JOB_FIGHTER":            "item/weapon/long_sword1.png",
    "JOB_FIRE_ELEMENTALIST":  "gui/spells/fire/foxfire.png",
    "JOB_FORGEWRIGHT":        "gui/spells/forgecraft/kinetic_grapnel.png",
    "JOB_GLADIATOR":          "item/weapon/trident1.png",
    "JOB_HEDGE_WIZARD":       "item/armour/headgear/hat1.png",
    "JOB_HEXSLINGER":         "item/weapon/ranged/sling1.png",
    "JOB_HUNTER":             "item/weapon/ranged/shortbow1.png",
    "JOB_ICE_ELEMENTALIST":   "gui/spells/ice/freeze.png",
    "JOB_MIRROR_MASTER":      "frogcrawl/mirror_crystal.png",
    "JOB_MONK":               "item/armour/robe1.png",
    "JOB_MYSTIC":             "item/talisman/maw.png",
    "JOB_NECROMANCER":        "gui/spells/necromancy/animate_dead.png",
    "JOB_NOBLE":              "player/head/crown_gold1.png",
    "JOB_REAVER":             "item/weapon/morningstar1.png",
    "JOB_SHAPESHIFTER":       "item/talisman/dragon.png",
    "JOB_STALKER":            "item/talisman/blade.png",
    "JOB_SUMMONER":           "gui/spells/summoning/summon_small_mammal.png",
    "JOB_WANDERER":           "gui/abilities/hop.png",
    "JOB_WARPER":             "gui/spells/translocation/blink.png",
    "JOB_FROG_PRIEST":        "dngn/altars/ecumenical.png",
    "JOB_MAGIC_EATER":        "item/wand/gem_glass.png",
}


def sync_misc_atlas(fc_src: Path, rltiles: Path) -> None:
    """Pack real sprites for Gods (27), Artifacts (148), Spells (171), and Builds (72) into atlas 8."""
    tile_order: List[Path] = []
    tile_index: Dict[Path, Tuple[int, int]] = {}

    def register(png: Path) -> Dict[str, object]:
        assert_cc0_safe(png, rltiles)
        if png not in tile_index:
            idx = len(tile_order)
            tile_order.append(png)
            tile_index[png] = (idx % MISC_COLS, idx // MISC_COLS)
        c, r = tile_index[png]
        return {"a": ATLAS_MISC_ID, "c": c, "r": r, "tint": "FFFFFF"}

    # 1. Gods (27)
    gods_path = REPO_ROOT / "site/data/frogcrawl/gods.json"
    gods = json.loads(gods_path.read_text(encoding="utf-8"))
    for g in gods:
        rel = GOD_ALTAR_PNGS.get(g["name"])
        if not rel:
            raise KeyError(f"No altar sprite mapped for god {g['name']!r}")
        g["sprite"] = register(rltiles / rel)

    # 2. Artifacts (148)
    stem_to_png: Dict[str, Path] = {}
    for sub in ("frogcrawl", "item"):
        base = rltiles / sub
        if not base.is_dir():
            continue
        for root, _, files in os.walk(base):
            for fn in sorted(files):
                if fn.endswith(".png"):
                    full_p = Path(root) / fn
                    if not is_cc0_safe(full_p, rltiles):
                        continue
                    st = Path(fn).stem.lower()
                    if st not in stem_to_png:
                        stem_to_png[st] = full_p

    art_txt = (fc_src / "art-data.txt").read_text(encoding="utf-8", errors="ignore")
    art_info: Dict[str, Dict[str, Optional[str]]] = {}
    for blk in re.split(r"\n(?=NAME:\s)", art_txt):
        m_nm = re.search(r"^NAME:\s*(.+)$", blk, re.M)
        if not m_nm:
            continue
        nm = m_nm.group(1).strip()
        m_en = re.search(r"^ENUM:\s*(.+)$", blk, re.M)
        m_tl = re.search(r"^TILE:\s*(.+)$", blk, re.M)
        info = {
            "enum": m_en.group(1).strip() if m_en else None,
            "tile": m_tl.group(1).strip().lower() if m_tl else None,
        }
        art_info[nm.lower()] = info
        if info["enum"]:
            art_info[info["enum"].lower()] = info

    arts_path = REPO_ROOT / "site/data/frogcrawl/artifacts.json"
    arts_doc = json.loads(arts_path.read_text(encoding="utf-8"))
    for a in arts_doc["items"]:
        nm = str(a["name"]).lower()
        en = str(a.get("enum") or "").lower()
        info = art_info.get(en) or art_info.get(nm) or art_info.get("the " + nm)
        png: Optional[Path] = None
        if info and info["tile"]:
            t = info["tile"]
            for cand in (t, t.replace("tile_", ""), t.replace("urand_", "unrand_"), t.replace("unrand_", "urand_"), t.replace("spwpn_", "")):
                if cand in stem_to_png:
                    png = stem_to_png[cand]
                    break
        if png is None and en:
            short = en.replace("unrand_", "")
            for cand in (en, short, "urand_" + short, "spwpn_" + short):
                if cand in stem_to_png:
                    png = stem_to_png[cand]
                    break
        if png is None:
            raise RuntimeError(f"Unmatched FrogCrawl artifact sprite: {a['name']} ({en})")
        a["sprite"] = register(png)

    # 3. Spells (171)
    spell_tiles: Dict[str, Path] = {}
    parse_tile_txt(rltiles, "dc-spells.txt", spell_tiles)
    spl_txt = (fc_src / "spl-data.h").read_text(encoding="utf-8", errors="ignore")
    spl_map: Dict[str, str] = {}
    for blk in re.split(r"\n\{\s*\n\s*SPELL_", spl_txt)[1:]:
        m_en = re.match(r"([A-Z0-9_]+)\s*,", blk)
        m_tl = re.search(r"(TILEG_[A-Z0-9_]+)", blk)
        if m_en and m_tl:
            spl_map["SPELL_" + m_en.group(1)] = m_tl.group(1).replace("TILEG_", "")

    spells_path = REPO_ROOT / "site/data/frogcrawl/spells.json"
    spells = json.loads(spells_path.read_text(encoding="utf-8"))
    for s in spells:
        en = str(s.get("enum") or "")
        png = None
        if en in EXPLICIT_SPELL_PNGS:
            png = rltiles / EXPLICIT_SPELL_PNGS[en]
        else:
            sym = spl_map.get(en)
            if sym and sym in spell_tiles:
                png = spell_tiles[sym]
        if png is None:
            raise RuntimeError(f"Unmatched FrogCrawl spell sprite: {s['name']} ({en})")
        s["sprite"] = register(png)

    # 4. Builds (32 Species + 10 Personalities + 30 Backgrounds = 72)
    builds_path = REPO_ROOT / "site/data/frogcrawl/builds.json"
    builds = json.loads(builds_path.read_text(encoding="utf-8"))
    for r in builds.get("races", []):
        en = r.get("enum")
        rel = SPECIES_PNGS.get(en) if en else PERSONALITY_PNGS.get(r["name"])
        if not rel:
            raise KeyError(f"No sprite mapped for race/personality {r['name']!r} ({en})")
        r["sprite"] = register(rltiles / rel)
    for c in builds.get("classes", []):
        en = c.get("enum")
        rel = BACKGROUND_PNGS.get(en)
        if not rel:
            raise KeyError(f"No sprite mapped for background {c['name']!r} ({en})")
        c["sprite"] = register(rltiles / rel)

    error_pngs = [str(p) for p in tile_order if p.name == "error.png"]
    if error_pngs:
        raise RuntimeError(f"Fallback error.png leaked into misc atlas: {error_pngs}")

    atlas_out = REPO_ROOT / "site/assets/tiles/atlas_frogcrawl_misc.png"
    w, h = build_montage(tile_order, MISC_COLS, atlas_out)
    max_c, max_r = w // 32, h // 32
    for sp in (
        [g["sprite"] for g in gods]
        + [a["sprite"] for a in arts_doc["items"]]
        + [s["sprite"] for s in spells]
        + [r["sprite"] for r in builds.get("races", [])]
        + [c["sprite"] for c in builds.get("classes", [])]
    ):
        assert 0 <= sp["c"] < max_c and 0 <= sp["r"] < max_r, f"OOB misc sprite: {sp}"

    gods_path.write_text(json.dumps(gods, indent=2) + "\n", encoding="utf-8")
    arts_path.write_text(json.dumps(arts_doc, indent=2) + "\n", encoding="utf-8")
    spells_path.write_text(json.dumps(spells, indent=2) + "\n", encoding="utf-8")
    builds_path.write_text(json.dumps(builds, indent=2) + "\n", encoding="utf-8")

    size_kb = atlas_out.stat().st_size / 1024.0
    print(
        f"[misc] Packed {len(tile_order)} unique icons -> {atlas_out.name} ({w}x{h}, {size_kb:.1f} KB); "
        f"{len(gods)} gods, {len(arts_doc['items'])} artifacts, {len(spells)} spells, "
        f"{len(builds.get('races', [])) + len(builds.get('classes', []))} builds matched."
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Build FrogCrawl Compendium 32x32 sprite atlases.")
    ap.add_argument("--frogcrawl-source", type=Path, default=DEFAULT_FC_SRC)
    ap.add_argument("--unknown-license-md", type=Path, default=DEFAULT_UNKNOWN_MD)
    args = ap.parse_args()

    UNKNOWN_LICENSE_FILES.clear()
    UNKNOWN_LICENSE_FILES.update(load_unknown_license_set(args.unknown_license_md))
    print(f"[cc0-audit] Loaded {len(UNKNOWN_LICENSE_FILES)} TILES_UNDER_UNKNOWN_LICENSE.md exclusions (0 non-CC0 / 0 UNUSED allowed).")

    fc_src = args.frogcrawl_source.resolve()
    rltiles = fc_src / "rltiles"
    if not rltiles.is_dir():
        print(f"ERROR: rltiles directory not found at {rltiles}", file=sys.stderr)
        return 1

    sync_branches(rltiles)
    sync_monsters(fc_src, rltiles)
    sync_misc_atlas(fc_src, rltiles)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
